"""Companion workspaces use the installed Windows apps without power-plan changes."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
import re
import time


def explorer_project():
    import win32gui
    from win32com.client import Dispatch
    hwnd = win32gui.GetForegroundWindow()
    if win32gui.GetClassName(hwnd) != "CabinetWClass":
        return None
    matches = []
    for window in Dispatch("Shell.Application").Windows():
        if window.HWND == hwnd:
            document = window.Document
            selected = document.SelectedItems()
            if selected.Count == 1:
                item = selected.Item(0)
                if not item.IsFolder:
                    return None
                matches.append(Path(item.Path))
            elif not selected.Count:
                matches.append(Path(document.Folder.Self.Path))
            else:
                return None
    return matches[0] if len(matches) == 1 else None


def recent_project():
    # Read the IDE's own history, including projects opened outside Mochi.
    base = Path(os.environ["APPDATA"])
    for app in ("Antigravity IDE", "Antigravity"):
        db = base / app / "User/globalStorage/state.vscdb"
        if not db.is_file():
            continue
        try:
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=.3)) as conn:
                row = conn.execute("SELECT value FROM ItemTable WHERE key='history.recentlyOpenedPathsList'").fetchone()
            if row:
                for entry in json.loads(row[0])["entries"]:
                    if "folderUri" not in entry:
                        continue
                    uri = urlsplit(entry["folderUri"])
                    path = unquote(uri.path)
                    if uri.scheme == "file" and not uri.netloc and re.match(r"^/[a-zA-Z]:/", path):
                        return Path(path[1:])
                    return None
        except (sqlite3.Error, ValueError, KeyError, TypeError, OSError):
            continue
    return None


def open_discord(manager, executor):
    def visible():
        return next((w for w in manager.get_application_windows("discord")
                     if w["process_name"].lower() == "discord.exe" and w["title"].strip()), None)

    window = visible()
    if not window:
        # A tray process alone is not an open Discord window.
        exe = Path(os.environ["LOCALAPPDATA"]) / "Discord/Discord.exe"
        if exe.is_file():
            subprocess.Popen([str(exe)])
        else:
            executor.execute({"intent":"open_app", "action":"open", "target":"discord"}, confirm=False)
        deadline = time.monotonic()+10
        while not window and time.monotonic() < deadline:
            time.sleep(.25)
            window = visible()
    if not window:
        return "I couldn't verify a Discord window."
    if not manager.activate_window(window["hwnd"]):
        return "Discord is open, but I couldn't bring it forward."
    return "Discord is open."


def wait_for_ide(manager, folder=None):
    deadline = time.monotonic()+12
    while True:
        for window in manager.get_application_windows("antigravity"):
            title = window["title"].casefold()
            if "antigravity" not in title:
                continue
            if not folder or folder.name.casefold() in re.split(r" [\u2013\u2014-] ",title):
                return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(.25)


def open_project(name):
    from core.workspace_interaction import application_manager, workspace_manager
    name = name.strip(" '\"")
    if name in ("last", "previous", "most recent", "recent"):
        path = recent_project()
        if not path or not path.is_dir():
            return "I couldn't find the last local project in Antigravity. Select it in Explorer."
    elif name in ("this", "that", "it", "selected", "this selected", "my", "current", "this project", "this folder", "current project"):
        path = explorer_project()
        if not path:
            return "Which project? Say open Mochi in Antigravity, or select a folder in Explorer."
    else:
        from win32com.shell import shell, shellcon
        if re.search(r'[:/\\]|^\.+$',name):
            return "Please use the folder name, or select the project in Explorer."
        desktop = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))
        matches = workspace_manager.find_folders(name,[desktop,*workspace_manager.get_standard_search_bases()])
        if len(matches)!=1:
            return ("I found several matches." if matches else "I couldn't find that project.") + \
                   " Select the folder in Explorer and say open this project in Antigravity."
        path = matches[0]
    return launch_project(path)


def launch_project(path):
    from core.workspace_interaction import application_manager, workspace_manager
    if not path.is_dir() or not workspace_manager.is_safe_path(path)[0]:
        return "Please select a local project folder."
    result = application_manager.open_workspace_in_antigravity(path)
    if result["success"]:
        if not wait_for_ide(application_manager,path):
            return f"I couldn't verify {path.name} in the Antigravity window."
        workspace_manager.track_workspace(path)
    return result["message"]


class Modes:
    def __init__(self):
        self.game_until = 0

    def handle(self, phrase, executor, drafts=None):
        from core.workspace_interaction import application_manager, browser_interaction_manager
        s = re.sub(r"\banti[ -]gravity\b","antigravity",phrase)
        project = re.fullmatch(r"(?:open|load|launch|reopen) (?:the |my )?(.+?) (?:in|into|with|using|on|through) "
                               r"(?:(?:the|my) )?antigravity(?: i ?d ?e?)?(?: please)?",s)
        if project and not re.search(r"\b(?:study|steady|studying) (?:mode|setup|workspace)\b",s) and not re.search(r"\b(?:type|write|chat|panel|and)\b",project[1]):
            name = re.sub(r"^(?:project|folder|workspace) | (?:project|folder|workspace)$","",project[1])
            result = open_project(name)
            if drafts and result.startswith(("I couldn't find that project", "I found several matches")):
                from core.mochi_language import suggest
                return suggest(name, "project", drafts) or result
            return result
        if re.fullmatch(r"(?:open|load|launch|reopen) (?:the |my )?(?:this|that|selected|current|last|previous) (?:folder|project|workspace) (?:in|into|with|using|on) .*(?:gravity|integrity).*", s):
            return "Please say open this folder in Antigravity, or open the last project in Antigravity."
        if self.game_until:
            active = time.monotonic() < self.game_until
            self.game_until = 0
            if s in ("cancel", "cancel preview", "no"):
                return "Gaming mode cancelled."
            if s in ("yes", "yes apply", "yes apply it", "discord", "both", "open both"):
                s = "with discord"
            if s in ("game only", "with discord"):
                if not active:
                    return "Please ask for gaming mode again."
                from core.os.workspace_manager import workspace_manager
                profile = workspace_manager.get_workspace("gaming")[1]
                steps = profile["steps"] + (profile["optional_actions"] if s=="with discord" else [])
                replies = []
                for step in steps:
                    if step["tool"] == "open_app" and step["args"]["target"] == "discord":
                        replies.append(open_discord(application_manager, executor))
                    elif step["tool"] == "open_app":
                        result = executor.execute({"intent":"open_app","action":"open",
                                                   "target":step["args"]["target"]},confirm=False)
                        replies.append(result["message"])
                return " ".join(replies) or "No gaming apps configured."
        mode = re.fullmatch(r"(?:(?:open|launch|activate|start|enable|switch to|go into|turn on|enter|put me in) )?"
                            r"(?:(?:my|the) )?(study|steady|studying|gaming|game) (?:mode|workspace|setup)(?: (.*))?",s)
        if not mode:
            return None
        if mode[1] in ("game","gaming"):
            if mode[2] not in (None, "please"):
                return None
            self.game_until = time.monotonic()+90
            return {"gaming":True, "text":"Start Valorant and Discord? Say yes, game only, or cancel."}
        return start_study(mode[2] or "", executor, application_manager, browser_interaction_manager)


# Only explicit app choices can change the default study workspace.
APP_CHOICE = re.compile(
    r"\b(?:(?P<skip>don'?t|do not|dont|never|without|skip|no|instead of) )?"
    r"(?:(?:open|launch|start|use|include|add|opening|with) )?(?:the )?"
    r"(?P<app>antigravity(?: i ?d ?e?)?|note ?pad|chat ?g ?p ?t|you ?tube|chrome)\b"
)


def study_plan(tail):
    tail = tail.replace("\u2019", "'")
    apps = {"antigravity", "chatgpt"}
    excluded = set()
    def choice(match):
        app = match["app"].replace(" ", "")
        if app.startswith("antigravity"):
            app = "antigravity"
        (excluded if match["skip"] else apps).add(app)
        return " "

    topic = " ".join(APP_CHOICE.sub(choice, tail).split())
    topic = re.sub(r"^(?:(?:and|then|today|please|also|for|on|about|with|let's|lets|"
                   r"(?:we|i)(?: will|'ll| are going to| want to| would like to| can)|"
                   r"learn|study|practice|do|cover|explore|learning|studying|something like|"
                   r"search for|look up|resources for|a tutorial on|the topic is)\b *)+", "", topic)
    topic = re.sub(r"(?:\b(?:and|then|but|also|please|today|on|with|instead|in|resources|tutorials?) *)+$", "", topic).strip()
    if "chrome" in excluded:
        excluded.update(("chatgpt", "youtube"))
    if "youtube" in apps and not topic and "youtube" not in excluded:
        raise ValueError("What should I search for? Try study mode for Python.")
    if "youtube" in excluded:
        topic = ""
    # Do not forward an unparsed command or private dictation to a search engine.
    if topic and (len(topic)>100 or re.search(
            r"\b(?:open|launch|start|close|delete|send|write|type|password|skip|without|don'?t|do not|no|never)\b|[@/\\]", topic)):
        raise ValueError("Which topic or apps? Try study mode for Python with Notepad, without Antigravity.")
    for pattern, name in ((r"\bpython\b", "Python"), (r"\bnum ?py\b", "NumPy"),
                          (r"\bpandas\b", "pandas"), (r"\bnode ?j ?s\b", "Node.js")):
        topic = re.sub(pattern, name, topic)
    return apps - excluded, topic


def study_search(manager, topic):
    from comtypes import COMError
    from core.workspace_interaction.chrome_accessibility import ChromeWindow
    query = topic + " tutorial"
    url = "https://www.youtube.com/results?" + urlencode({"search_query": query})
    result = manager.open_chatgpt_in_chrome(url)
    if not result.get("success"):
        return False, "I couldn't launch YouTube in Chrome."
    deadline = time.monotonic()+6
    while time.monotonic() < deadline:
        for window in manager.get_application_windows("chrome"):
            try:
                page = urlsplit(ChromeWindow(window["hwnd"]).selected_url())
                if (page.hostname in ("youtube.com", "www.youtube.com") and page.path == "/results"
                        and parse_qs(page.query).get("search_query") == [query]):
                    return True, f"YouTube results for {topic} are open."
            except (RuntimeError, OSError, ValueError, COMError):
                continue
        time.sleep(.3)
    return False, "I couldn't verify the YouTube results tab."


def start_study(tail, executor, manager, browser):
    try:
        apps, topic = study_plan(tail)
    except ValueError as error:
        return str(error)
    opened, errors = [], []
    for app, label in (("antigravity", "Antigravity"), ("notepad", "Notepad")):
        if app not in apps:
            continue
        if not any(app in w["title"].lower() for w in manager.get_application_windows(app)):
            result = executor.execute({"intent":"open_app","action":"open","target":app},confirm=False)
            if not result.get("success"):
                errors.append(result["message"])
                continue
            if app == "notepad":
                deadline = time.monotonic()+5
                while not any(w["title"] for w in manager.get_application_windows(app)):
                    if time.monotonic() >= deadline:
                        errors.append("I couldn't verify the Notepad window.")
                        break
                    time.sleep(.2)
                else:
                    opened.append(label)
                continue
            if app == "antigravity" and not wait_for_ide(manager):
                errors.append("I couldn't verify the Antigravity window.")
                continue
        opened.append(label)
    if "chatgpt" in apps:
        result = browser.open_or_focus_chatgpt()
        if result.get("success"):
            opened.append("ChatGPT")
        else:
            errors.append(result["message"])
    search = ""
    if topic:
        ok, message = study_search(manager, topic)
        if ok:
            search = message
        else:
            errors.append(message)
    if not opened and not errors and not search:
        return "Which app should I open for study?"
    lines = [] if errors else ["Your study session is ready."]
    if opened:
        lines.append(" and ".join(opened) + (" are open." if len(opened)>1 else " is open."))
    return " ".join(lines + ([search] if search else []) + errors)
