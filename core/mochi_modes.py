"""Companion workspaces use the installed Windows apps without power-plan changes."""
from pathlib import Path
import re
import time


def explorer_project():
    import win32gui
    from win32com.client import Dispatch
    hwnd = win32gui.GetForegroundWindow()
    if win32gui.GetClassName(hwnd) != "CabinetWClass":
        return None
    for window in Dispatch("Shell.Application").Windows():
        if window.HWND == hwnd:
            selected = window.Document.SelectedItems()
            item = selected.Item(0) if selected.Count == 1 else None
            return Path(item.Path if item and item.IsFolder else window.Document.Folder.Self.Path)
    return None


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
    if name in ("this", "that", "my", "current", "this project", "this folder", "current project"):
        path = explorer_project() or workspace_manager.get_last_active_folder()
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

    def handle(self, phrase, executor):
        from core.workspace_interaction import application_manager, browser_interaction_manager
        s = re.sub(r"\banti[ -]gravity\b","antigravity",phrase)
        project = re.fullmatch(r"(?:open|load|launch) (?:the |my )?(.+?) (?:in|into|with|using|on) "
                               r"(?:the )?antigravity(?: i ?d ?e?)?",s)
        if project and not re.search(r"\b(?:type|write|chat|panel|and)\b",project[1]):
            name = re.sub(r"^(?:project|folder) | (?:project|folder)$","",project[1])
            return open_project(name)
        if self.game_until:
            active = time.monotonic() < self.game_until
            self.game_until = 0
            if s in ("cancel", "cancel preview", "no"):
                return "Gaming mode cancelled."
            if s in ("game only", "with discord"):
                if not active:
                    return "Please ask for gaming mode again."
                from core.os.workspace_manager import workspace_manager
                profile = workspace_manager.get_workspace("gaming")[1]
                steps = profile["steps"] + (profile["optional_actions"] if s=="with discord" else [])
                replies = []
                for step in steps:
                    if step["tool"] == "open_app":
                        result = executor.execute({"intent":"open_app","action":"open",
                                                   "target":step["args"]["target"]},confirm=False)
                        replies.append(result["message"])
                return " ".join(replies) or "No gaming apps configured."
        mode = re.fullmatch(r"(?:(?:open|launch|activate|start|enable|switch to|go into|turn on|enter|put me in) )?"
                            r"(?:(?:my|the) )?(study|studying|gaming|game) (?:mode|workspace|setup)(?: please)?",s)
        if not mode:
            return None
        if mode[1] in ("game","gaming"):
            self.game_until = time.monotonic()+90
            return {"gaming":True, "text":"Start Valorant? Say game only, with Discord, or cancel."}
        windows = [w for w in application_manager.get_application_windows("antigravity")
                   if "antigravity" in w["title"].lower()]
        if windows:
            ide = {"success":True,"message":"Antigravity is open."}
        else:
            ide = executor.execute({"intent":"open_app","action":"open","target":"antigravity"},confirm=False)
            if ide.get("success") and not wait_for_ide(application_manager):
                ide = {"success":False, "message":"I couldn't verify the Antigravity window."}
        browser = browser_interaction_manager.open_or_focus_chatgpt()
        if browser.get("success") and ide.get("success"):
            return "Study mode is ready. ChatGPT in Chrome and Antigravity."
        return ide["message"]+" "+browser["message"]
