"""Run local assistant commands without starting a second microphone or HUD."""
import logging
import re
import threading
from core.mochi_desktop import DesktopChanges
from core.mochi_modes import Modes

# The model's output is never submitted here. Restrict commands exposed to the
# browser even if a classification or a transcript is wrong.
SUPPORTED = {
    "desktop.list_windows", "desktop.switch_window", "desktop.get_context",
    "desktop.position", "desktop.split", "desktop.agent_panel",
    "browser.open_chatgpt", "open_app", "open_website", "web_search",
    "open_new_chrome_tab", "open_new_chrome_window", "local_search",
    "system_telemetry", "math_calculation", "media_control", "youtube_control",
    "write_to_notepad", "application.properties", "application.install_dir",
    "application.settings", "application.metadata", "application.status",
    "application.list_installed", "application.refresh", "fs_list_directory",
}
ACTIONS = {
    "system_control": {"volume_up","volume_down","mute","unmute","metrics","startup_status"},
    "browser_action": {"open_url", "reload_page"},
    "browser_tab_control": {"list_tabs","switch_tab","reload_page","new_tab","next_tab","previous_tab"},
    "window_control": {"switch","maximize","minimize","restore"},
    "spotify_control": {"play","pause","next","previous","current_track"},
}


def read_screen():
    from core.vision.models import CaptureTarget
    from core.vision.screen_understanding import screen_understanding_engine
    context = screen_understanding_engine.capture_screen_context(
        target=CaptureTarget.ACTIVE_WINDOW, include_base64=False)
    return screen_summary(context)


def screen_summary(context):
    """Keep distinct readable lines, with the active window first."""
    seen = set()
    lines = []
    for line in context.extracted_text.splitlines():
        line = " ".join(line.split())
        key = line.casefold().strip(" .:")
        if not key or key in seen or key in ("accessible controls", "visible screen text (ocr)"):
            continue
        if "redacted_sensitive_field" in key or key == context.window_title.casefold():
            continue
        seen.add(key)
        lines.append(line)
    text = ". ".join(part.rstrip(".") for part in lines)
    title = context.window_title or "the active window"
    if not text:
        return f"I couldn't read text from {title}."
    if len(text) > 800:
        text = text[:800].rsplit(" ",1)[0]+"..."
    return f"{title}. {text}"


class Assistant:
    def __init__(self):
        self.changes = DesktopChanges()
        self.modes = Modes()
        self.lock = threading.Lock()
        self.executor = self.drafts = None

    def warm(self):
        from core.ai.intelligence_router import intelligence_router
        from modules.system.executor import CommandExecutor
        from core.input_box_drafts import InputBoxDrafts
        self.router = intelligence_router
        if self.drafts is None:
            self.drafts = InputBoxDrafts()
        if self.executor is None:
            self.executor = CommandExecutor()

    def handle(self, text):
        if not self.lock.acquire(blocking=False):
            return {"text":"I'm still handling a desktop request. Please try again."}
        try:
            import pythoncom
            pythoncom.CoInitialize()
            try:
                result = self.route(text)
                return result if isinstance(result,dict) else {"text":result}
            finally:
                pythoncom.CoUninitialize()
        except OSError as exc:
            return {"text":str(exc)[:200]}
        except Exception as exc:
            logging.exception("Mochi desktop command failed")
            return {"text":f"Desktop command failed ({type(exc).__name__}). Check the Mochi log."}
        finally:
            self.lock.release()

    def route(self, text):
        text = re.sub(r"^(?:(?:please|can you|could you|would you|just)\s+)+","",text.strip(),flags=re.I)
        s = re.sub(r"[\s,.!?;:]+", " ", text.lower()).strip()
        s = re.sub(r"\bwall ?papers?\b", "wallpaper", s)
        s = re.sub(r"^(?:i want (?:you )?to|i need (?:you )?to|let['\u2019]?s|go ahead and) ", "", s)
        s = re.sub(r"^(?:get ready (?:to|for) |time to )?(study|play games|game|gaming)$",
                   lambda m:"study mode" if m[1]=="study" else "gaming mode",s)
        s = re.sub(r"^openchat\b","open chat",s)
        # Correct recognizer substitutions only in an explicit browser command.
        if re.fullmatch(r"(?:open|launch|go to) (?:charge bitty|charge gpt|chat g p tea|"
                        r"chat gbt|chat jpt|cha[td] ?g ?p ?[td]) (?:in|on|and) "
                        r"(?:a |the )?(?:google )?chrome(?: tab)?", s):
            text = "Open ChatGPT in Chrome"
        if s == "prepare companion":
            self.warm()
            return None
        if re.match(r"^(?:do not|don't|never|dont)\b",s):
            return "Okay, nothing changed."
        s = re.sub(r"\b(?:attentic|authentic|anti|antique)[ -]gravity\b", "antigravity", s)
        if self.modes.game_until or re.search(r"\b(mode|workspace|setup|anti[ -]?gravity)\b", s):
            self.warm()
            result = self.modes.handle(s, self.executor)
            if result:
                return result
        if s == "cancel preview":
            return self.changes.request(s)
        if not re.search(r"\b(?:type|write|draft|edit|replace|send|search)\b", s):
            change = self.changes.request(s)
            if change:
                return change
        if re.fullmatch(r"(?:read|describe|analyse|analyze|explain|scan|inspect|what is on|what's on|whats on|what do you see on) (?:my |the |this )?(?:screen|active window)(?: right now)?",s):
            return read_screen()
        self.warm()
        if s in ("yes","send"):
            return "Say yes, send it to approve a verified draft." if self.drafts.pending else None
        draft = self.drafts.handle(text)
        if draft:
            return draft
        req = self.router.route(text, ai_mode=False)
        intent = req.intent.lower()
        if intent in ("screen_analysis","screen.analyze","screen.explain","screen_understanding.analyze"):
            return read_screen()
        if intent == "help":
            from core.capability_service import capability_service
            return capability_service.get_help_overview()
        if s in ("system status","system metrics","cpu usage","memory usage"):
            return self.executor.execute({"intent":"system_control","action":"metrics"})["message"]
        if intent not in SUPPORTED and req.action not in ACTIONS.get(intent,set()):
            if intent in ("conversation","informational_question","unknown","local_reflex","social_humor","reasoning"):
                return None
            return "That action isn't enabled in the companion."
        node = {**req.entities, "intent":intent, "action":req.action,
                "target":req.target or req.entities.get("target"), "raw":text}
        result = self.executor.execute(node, confirm=False)
        if result.get("pending_confirmation"):
            return "That command needs approval in the full assistant."
        if result.get("choices") and intent in ("desktop.position","desktop.split","desktop.agent_panel",
                                               "browser.open_chatgpt","desktop.switch_window"):
            def resume(selection):
                from core.workspace_interaction import application_manager, browser_interaction_manager
                if intent == "browser.open_chatgpt":
                    return browser_interaction_manager.open_or_focus_chatgpt(selection)["message"]
                if intent == "desktop.switch_window":
                    return application_manager.switch_visible_window(node["target"], selection)["message"]
                from core.workspace_interaction.window_layout import run_layout
                layout = run_layout(intent,node,selection)
                if layout.get("choices"):
                    self.drafts.remember_choices(layout["choices"],resume)
                return layout["message"]
            self.drafts.remember_choices(result["choices"],resume)
        return result.get("message") or "I couldn't verify that action."
