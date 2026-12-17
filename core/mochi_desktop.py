"""Local wallpaper and Explorer icon previews. Never move desktop files."""
import ctypes
import os
from pathlib import Path
import re
import time

ROOT = Path(__file__).resolve().parents[1]


def wallpaper():
    path = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.user32.SystemParametersInfoW(115, len(path), path, 0):
        raise OSError("Windows could not read the current wallpaper.")
    return path.value


def set_wallpaper(path):
    if not Path(path).is_file():
        raise OSError("That wallpaper file is no longer available.")
    if not ctypes.windll.user32.SystemParametersInfoW(20, 0, ctypes.c_wchar_p(path), 3):
        raise OSError("Windows refused the wallpaper change.")
    if os.path.normcase(wallpaper()) != os.path.normcase(path):
        raise OSError("Windows did not confirm the wallpaper change.")


class DesktopIcons:
    def __init__(self):
        from win32com.client import Dispatch
        from win32com.shell import shell, shellcon
        import pythoncom
        desktop = Dispatch('Shell.Application').Windows().FindWindowSW(0, 0, 8, 0, 1)
        sp = desktop._oleobj_.QueryInterface(pythoncom.IID_IServiceProvider)
        browser = sp.QueryService(shell.SID_SShellBrowser, shell.IID_IShellBrowser)
        self.view = browser.QueryActiveShellView().QueryInterface(shell.IID_IFolderView)
        folder = self.view.GetFolder(shell.IID_IShellFolder)
        self.items = {}
        for i in range(self.view.ItemCount(shellcon.SVGIO_ALLVIEW)):
            item = self.view.Item(i)
            name = folder.GetDisplayNameOf([item], 0)
            flags = folder.GetAttributesOf([[item]], shellcon.SFGAO_FOLDER | shellcon.SFGAO_LINK)
            group = 1 if flags & shellcon.SFGAO_LINK else 0 if flags & shellcon.SFGAO_FOLDER else 2
            key = folder.GetDisplayNameOf([item], shellcon.SHGDN_FORPARSING)
            self.items[key] = (item, group, name)

    def positions(self):
        return {k:self.view.GetItemPosition(v[0]) for k,v in self.items.items()}

    def plan(self):
        import win32api
        if self.view.GetAutoArrange():
            raise OSError("Turn off Auto arrange icons in Desktop View before sorting.")
        if win32api.GetSystemMetrics(80) != 1:
            raise OSError("Desktop sorting currently needs a single display.")
        dx, dy = self.view.GetSpacing(0, 0)
        if not dx or not dy:
            raise OSError("Windows could not read the desktop grid.")
        slots = self.positions().values()
        left = min(x for x,y in slots) % dx
        top = min(y for x,y in slots) % dy
        rows = max(1, (win32api.GetSystemMetrics(1)-top)//dy)
        keys = sorted(self.items, key=lambda k:(self.items[k][1], self.items[k][2].casefold()))
        return {k:(left+i//rows*dx, top+i%rows*dy) for i,k in enumerate(keys)}

    def apply(self, layout):
        from win32com.shell import shellcon
        if self.view.GetAutoArrange() or self.items.keys() != layout.keys():
            raise OSError("The desktop changed. Please preview the sort again.")
        for k, pos in layout.items():
            self.view.SelectAndPositionItem(self.items[k][0], pos, shellcon.SVSI_POSITIONITEM)
        if self.positions() != layout:
            raise OSError("Windows did not keep the requested icon positions.")


WALLPAPERS = {
    "anime.png":"Sunset over the bay",
    "aurora.png":"Northern lights by the lake",
    "spring.png":"Spring train through the hills",
    "office.png":"Rainy detective office",
}


def previous_background(current):
    """Recover the Windows history entry immediately preceding a Mochi image."""
    import winreg
    if Path(current) not in [ROOT/file for file in WALLPAPERS]:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Wallpapers") as key:
            newest = winreg.QueryValueEx(key, "BackgroundHistoryPath0")[0]
            previous = winreg.QueryValueEx(key, "BackgroundHistoryPath1")[0]
        if Path(newest) == Path(current) and not previous.startswith("\\\\") and Path(previous).is_file():
            return previous
    except OSError:
        pass
    return None


class DesktopChanges:
    def __init__(self):
        self.pending = None
        self.previous_layout = self.previous_wallpaper = None
        self.last_preview = None
        self.last_change = None
        self.restored = False
        self.style_until = 0

    def request(self, s):
        if self.style_until:
            active = time.monotonic() < self.style_until
            self.style_until = 0
            if s in ("cancel", "cancel preview", "no"):
                return "Cancelled. Your desktop is unchanged."
            if active and re.fullmatch(r"(?:i want |show me |give me )?(?:the )?(?:northern light(?:ing)?s?|"
                                       r"aurora|spring|rainy office|sunset|anime|dark|bright|lake|surprise me)", s):
                s += " wallpaper"
        if s in ("undo", "restore", "undo it", "restore it", "go back"):
            s = "undo " + (self.last_change or "wallpaper")
        if s in ("apply", "apply it", "apply the out", "apply changes", "apply the changes", "apply this"):
            if not self.pending:
                return "Please preview that change first."
            s = "apply " + self.pending[1]
        if s in ("cancel", "no", "cancel preview"):
            if self.pending:
                self.pending = None
                return "Cancelled. Your desktop is unchanged."
            return None
        if s in ("apply wallpaper", "apply layout", "apply sort"):
            plan, self.pending = self.pending, None
            if not plan or time.monotonic()-plan[0] > 90:
                return "Please preview that change first."
            _, kind, before, after = plan
            if (kind == "wallpaper") != (s == "apply wallpaper"):
                return "That didn't match the preview. Nothing changed."
            if kind == "wallpaper":
                if wallpaper() != before:
                    return "The wallpaper changed. Preview again."
                if Path(before) == Path(after):
                    return "That wallpaper is already in use."
                set_wallpaper(after)
                self.previous_wallpaper = before
                self.last_change = "wallpaper"
                self.restored = False
                return "Wallpaper applied. Say undo wallpaper to restore it."
            icons = DesktopIcons()
            if icons.positions() != before or icons.plan() != after:
                return "Desktop icons changed. Please preview again."
            self.previous_layout = before
            try:
                icons.apply(after)
            except Exception:
                icons.apply(before)
                return "Windows could not sort the icons. I restored their positions."
            self.last_change = "layout"
            return "Icons sorted. Say undo layout to restore their positions."
        self.pending = None
        if s in ("undo layout", "undo sort", "restore desktop layout"):
            if not self.previous_layout:
                return "No previous icon layout in this session."
            DesktopIcons().apply(self.previous_layout)
            self.previous_layout = self.last_change = None
            return "Icon positions restored."
        if re.fullmatch(r"(?:undo|restore|revert|bring back)(?: (?:my|the|previous|old|original|last))* (?:wallpaper|desktop background)(?: change)?",s):
            if not self.previous_wallpaper and not self.restored:
                self.previous_wallpaper = previous_background(wallpaper())
            if not self.previous_wallpaper:
                return "I couldn't find a previous wallpaper to restore."
            set_wallpaper(self.previous_wallpaper)
            self.previous_wallpaper = self.last_change = None
            self.restored = True
            return "Wallpaper restored."
        if re.search(r"\b(wallpaper|desktop background)\b", s) and not s.startswith(("type ", "write ", "search ", "open ")):
            if re.search(r"\b(current|using)\b", s):
                return "Your wallpaper is " + (Path(wallpaper()).name or "managed by Windows") + "."
            styles = [(r"office|rainy|rain|detective|pixel","office.png"),
                      (r"aurora|night|lake|northern light(?:ing)?s?|dark","aurora.png"),
                      (r"spring|train|green|daytime|bright","spring.png"),
                      (r"sunset|bay|rooftop","anime.png")]
            file = next((name for pattern,name in styles if re.search(r"\b(?:"+pattern+r")\b",s)),None)
            before = wallpaper()
            if not file:
                if not re.search(r"\b(anime|another|next|different|random|surprise|new|unique)\b",s):
                    self.style_until = time.monotonic()+90
                    return {"text":"What style? Anime, northern lights, spring, sunset or rainy office?", "styles":True}
                choices = list(WALLPAPERS)[:3]
                start = self.last_preview if self.last_preview in choices else Path(before).name
                if start in choices:
                    index = choices.index(start)+1
                    choices = choices[index:]+choices[:index]
                file = next(name for name in choices if ROOT/name != Path(before))
            name = WALLPAPERS[file]
            if not before or not Path(before).is_file():
                return name+". I can't back up your current wallpaper, so I won't change it."
            if Path(before) == ROOT/file:
                return name+" is already on your desktop. Ask for another wallpaper."
            self.last_preview = file
            self.pending = time.monotonic(), "wallpaper", before, str(ROOT/file)
            return {"text":name+". Say apply, another one, or cancel.", "preview":file}
        if re.search(r"\b(desktop|icons)\b",s) and re.search(r"\b(sort|organize|organise|arrange|tidy|clean|mess|messy|cluttered|declutter|sort out)\b",s):
            icons = DesktopIcons()
            if not icons.items:
                return "I found no desktop icons."
            self.pending = time.monotonic(), "layout", icons.positions(), icons.plan()
            return {"text": f"Group {len(icons.items)} icons by folders, shortcuts and files? Say apply layout or cancel.", "confirm": True}
        if re.fullmatch(r"(?:read|list|show|describe|what is on|what's on|whats on) (?:my |the )?desktop(?: icons| folders| files)?",s):
            names = sorted(item[2] for item in DesktopIcons().items.values())
            return f"{len(names)} desktop icons: " + ", ".join(names)
        return None
