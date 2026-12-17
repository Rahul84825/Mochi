"""Run local assistant commands without starting a second microphone or HUD."""
import logging
import re
import threading
import secrets
import time
from core.mochi_desktop import DesktopChanges
from core.mochi_modes import Modes
from core.mochi_language import layout, suggest, message_preview

# The model's output is never submitted here. Restrict commands exposed to the
# browser even if a classification or a transcript is wrong.
SUPPORTED = {
    "screen.explain", "verify_page_loaded", "open_browser", "youtube_search", "screenshot",
    "fs_read_file", "file_access", "file_management.search", "file_management.open",
    "project.inspect", "project.scan", "project.explain", "project.search_code",
    "project.find_symbol", "project.find_dependencies", "ai_management.list_providers",
    "ai.cache_stats", "content_generation", "explain_tool_execution", "follow_up",
    "typing.start", "typing.pause", "typing.stop", "typing.resume", "typing.correct",
    "desktop_interaction.search_app", "desktop_interaction.replace_selection",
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
    "memory_control":{"save"},
    "power_control":{"report"}, "terminal_execute":{"check_port"},
    "system_control": {"volume_up","volume_down","mute","unmute","metrics","startup_status"},
    "browser_action": {"open_url", "reload_page"},
    "browser_tab_control": {"list_tabs","switch_tab","reload_page","new_tab","next_tab","previous_tab"},
    "window_control": {"switch","maximize","minimize","restore"},
    "spotify_control": {"play","pause","next","previous","current_track","profile"},
}


# Never pass a generic "yes" or a model-generated answer to the executor.
# Review is bound to the parsed command stored on the server.
REVIEW = {
    "close_app":{"close"}, "fs_create_folder":{"create_folder"}, "fs_create_file":{"create_file"},
    "file_management.create_file":{"create_file"}, "terminal_execute":{"run_command"},
    "system_control":{"lock_pc","sleep_pc","restart_pc","shutdown_pc","enter_standby"},
    "spotify_control":{"create_playlist","delete_playlist","replace_playlist"},
    "project_control":{"switch_project"}, "project.create_file":{"project.create_file"},
    "project.patch_file":{"project.patch_file"}, "project.rollback_patch":{"project.rollback_patch"},
    "ai.update_provider":{"ai.update_provider"}, "ai_management.clear_cache":{"clear_cache"},
    "ai.forget_cache":{"ai.forget_cache"},
}


def filesystem_result(node):
    from modules.system import filesystem_crud as files
    path = node.get("path") or node.get("target") or ""
    if node["intent"] == "fs_list_directory":
        return files.list_directory(None if path == "current" else path)["message"]
    if node["intent"] == "fs_read_file":
        result = files.read_file(path)
        return (result["message"] + " " + result.get("content", "")[:800]).strip()
    if node["intent"] == "fs_create_folder":
        return files.create_folder(path)["message"]
    return files.create_file(path, content=node.get("content", ""))["message"]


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
    # Put actionable alerts ahead of menus and repeated OCR fragments.
    alerts = re.compile(r"\b(error|failed|warning|denied|cannot|missing|exception|not found)\b",re.I)
    lines.sort(key=lambda line: 0 if alerts.search(line) else 2 if re.fullmatch(
        r"(?i:file|edit|view|help|menu|settings|close|minimize|maximize|new tab|back|forward|text editor)",line) else 1)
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
        self.review = None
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

    def approve(self, token):
        with self.lock:
            if not self.review or token != self.review[0]:
                return "That review is no longer active."
            _, expiry, node = self.review
            self.review = None
            if time.monotonic() > expiry:
                return "That review expired. Please repeat the command."
            if node["intent"].startswith("fs_"):
                return filesystem_result(node)
            result = self.executor.execute(node, confirm=True)
            return result.get("message") or "I could not verify that action."

    def place(self, placements):
        from core.workspace_interaction.window_layout import run_layout
        intent = "desktop.split" if len(placements)==2 else "desktop.position"
        node = {"intent":intent,"action":intent.split(".")[1],"placements":placements,
                "target":placements[0][0],"side":placements[0][1]}
        def report(result):
            if result.get("choices"):
                self.drafts.remember_choices(result["choices"],lambda choice:report(run_layout(intent,node,choice)))
            return result["message"]
        return report(self.executor.execute(node,confirm=False))

    def route(self, text):
        self.review = None
        text = re.sub(r"^(?:hey\s+)?mochi\b[,\s:]+","",text.strip(),flags=re.I)
        text = re.sub(r"^(?:(?:please|can you|could you|would you|just)\s+)+","",text.strip(),flags=re.I)
        s = re.sub(r"[\s,.!?;:]+", " ", text.lower()).strip()
        s = re.sub(r"\bwall ?papers?\b", "wallpaper", s)
        s = re.sub(r"^(?:i want (?:you )?to|i need (?:you )?to|let['\u2019]?s|go ahead and) ", "", s)
        s = re.sub(r"^(?:get ready (?:to|for) |time to )?(study|play games|game|gaming)$",
                   lambda m:"study mode" if m[1]=="study" else "gaming mode",s)
        s = re.sub(r"^openchat\b","open chat",s)
        if re.fullmatch(r"(?:open|launch|start) (?:brief|brave|bra ve|brav)(?: browser)?",s):
            text = "Open Brave"
        if re.fullmatch(r"(?:open|launch|go to) (?:hi|high|h i) ?anime(?: in chrome)?",s):
            text = "Open HiAnime in Chrome" if s.endswith("in chrome") else "Open HiAnime"
        preview = message_preview(text)
        if preview:
            return preview
        placement = layout(s)
        if placement:
            self.warm()
            if isinstance(placement,str):
                if placement.startswith("Which side for "):
                    name = placement.split()[3].rstrip(",")
                    self.drafts.remember_choices([("left","left"),("right","right")],
                                                 lambda side:self.place([(name,side)]))
                return placement
            return self.place(placement)
        if re.fullmatch(r"(?:left|right)(?: side)?|on the (?:left|right)(?: side)?",s) and self.drafts and self.drafts.choice:
            return self.drafts.handle("left" if "left" in s else "right")
        local = re.fullmatch(r"open (?:the |my )?(file|folder|project) (?:called |named )?([^/\\:]+?)[.!?]?",text,re.I)
        if local and not re.search(r"\b(?:in|into|using|on|with|and|through)\b",local[2],re.I):
            self.warm()
            found = suggest(local[2],local[1].lower(),self.drafts)
            if found:
                return found
        search = re.fullmatch(
            r"(?:(?:open|launch|start) (?:google )?chrome[,\s]+(?:(?:and |then )+)?(?:search(?: for)?|look up|google)|"
            r"search (?:in|on) (?:google )?chrome(?: for)?)\s+(.+)", text, re.I)
        if search:
            self.warm()
            query = search[1].strip().rstrip(".")
            result = self.executor.execute({"intent":"web_search","action":"search","query":query,
                                            "browser":"chrome","provider":"google","raw":text}, confirm=False)
            return result["message"]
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
        if re.match(r"^(?:open|launch|load|reopen) .*\b(?:folder|project|workspace|this|that|it)\b", s):
            s = re.sub(r"\b(?:integrity|anti graviti|and gravity)(?= (?:ide|i d e|please)$|$)", "antigravity", s)
        if self.modes.game_until or re.search(r"\b(mode|workspace|setup|anti[ -]?gravity)\b", s):
            self.warm()
            result = self.modes.handle(s, self.executor, self.drafts)
            if result:
                return result
        if s == "cancel preview":
            return self.changes.request(s)
        if not re.search(r"\b(?:type|write|dictate|draft|compose|edit|replace|send|search)\b", s):
            change = self.changes.request(s)
            if change:
                return change
        if re.fullmatch(r"(?:read|describe|analyse|analyze|explain|scan|inspect|what is on|what's on|whats on|what do you see on) (?:my |the |this )?(?:screen|active window)(?: right now)?",s):
            return read_screen()
        self.warm()
        if s == "yes" and not self.drafts.choice:
            return "Say yes, send it to approve a verified draft." if self.drafts.pending else None
        # Keep dictated words out of the legacy unverified GUI paste path.
        text = re.sub(r"^(?:dictate|prepare a message saying)\s+", "type here ", text, flags=re.I)
        if s == "approve sending the message":
            text = "yes, send it"
        elif s == "cancel message draft":
            text = "no"
        note = re.fullmatch(r"(?:type|write) (.+?) (?:in|into) (?:the )?notepad[.!?]?", text, re.I | re.S)
        if note:
            text = "notepad type " + note[1]
        draft = self.drafts.handle(text)
        if draft:
            return draft
        if re.fullmatch(r"(?i)(?:type|write|draft) (?:in|into|on) .+", text):
            return "Which field? Focus it and say Mochi, type here, followed by your text."
        if re.match(r"^type\s+", text, re.I):
            return self.drafts.handle("type here " + text[5:])
        req = self.router.route(text, ai_mode=False)
        intent = req.intent.lower()
        if intent in ("screen_analysis","screen.analyze","screen_understanding.analyze"):
            return read_screen()
        if intent == "help":
            from core.capability_service import capability_service
            return capability_service.get_help_overview()
        if s in ("system status","system metrics","cpu usage","memory usage"):
            return self.executor.execute({"intent":"system_control","action":"metrics"})["message"]
        node = {**req.entities, "intent":intent, "action":req.action,
                "target":req.target or req.entities.get("target"), "raw":text}
        if req.action in REVIEW.get(intent, ()):
            token = secrets.token_urlsafe(24)
            self.review = token, time.monotonic()+60, node
            target = node.get("path") or node.get("target") or ""
            return {"review":token, "command":text, "target":str(target), "action":req.action,
                    "text":"Review this action in Mochi before I run it."}
        if intent in ("fs_list_directory", "fs_read_file"):
            return filesystem_result(node)
        if intent in ("social_humor", "social_personality"):
            from core.social_engine import social_engine
            if req.action == "set_tone":
                return social_engine.update_tone(node.get("tone") or node["target"] or "normal")
            if req.action == "roast":
                return social_engine.get_roast(node["target"] or "user")
            return None
        if intent not in SUPPORTED and req.action not in ACTIONS.get(intent,set()):
            if intent in ("conversation","informational_question","unknown","local_reflex","social_humor","reasoning"):
                return None
            if re.match(r"^(?:what|why|who|how|when|where|explain)\b", s):
                return None
            return "That command needs the full assistant. I did not run it."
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
