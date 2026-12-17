"""Companion workspaces use the installed Windows apps without power-plan changes."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from urllib.parse import unquote, urlsplit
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
    elif name in ("this", "that", "my", "current", "this project", "this folder", "current project"):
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
        project = re.fullmatch(r"(?:open|load|launch|reopen) (?:the |my )?(.+?) (?:in|into|with|using|on) "
                               r"(?:the )?antigravity(?: i ?d ?e?)?(?: please)?",s)
        if project and not re.search(r"\b(?:type|write|chat|panel|and)\b",project[1]):
            name = re.sub(r"^(?:project|folder) | (?:project|folder)$","",project[1])
            return open_project(name)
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
                            r"(?:(?:my|the) )?(study|studying|gaming|game) (?:mode|workspace|setup)(?: please)?",s)
        if not mode:
            return None
        if mode[1] in ("game","gaming"):
            self.game_until = time.monotonic()+90
            return {"gaming":True, "text":"Start Valorant and Discord? Say yes, game only, or cancel."}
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
            return "Your study session is ready. ChatGPT and Antigravity are open."
        return ide["message"]+" "+browser["message"]
