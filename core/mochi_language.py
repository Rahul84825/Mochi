"""Local command vocabulary. Never apply name corrections to message bodies."""
from difflib import SequenceMatcher
from pathlib import Path
import re
import os

APP = r"chat ?g ?p ?t|google chrome|chrome|anti[ -]?gravity|integrity|brave|brief|discord|notepad|spotify|file explorer|edge|whatsapp"
ALIASES = {"integrity":"antigravity", "brief":"brave", "googlechrome":"chrome",
           "fileexplorer":"explorer","edge":"msedge"}


def layout(phrase):
    if not re.match(r"^(?:split|snap|slide|put|move|place|arrange|divide)\b", phrase):
        return None
    matches = list(re.finditer(rf"\b(?:{APP})\b", phrase))
    names = [re.sub(r"[ -]", "", m[0]) for m in matches]
    names = [ALIASES.get(name,name) for name in names]
    sides = list(re.finditer(r"\b(left|right)(?:side)?\b", phrase))
    if not sides and not phrase.startswith(("split","divide")) and not re.search(r"side.by.side",phrase):
        return None
    if len(names) > 2 or len(set(names)) != len(names):
        return "Which two different app windows should I split?"
    if not names:
        return "Which two apps should I place side by side?"
    first = sides[0][1] if sides else "left"
    other = {"left":"right","right":"left"}
    if len(names)==1:
        if not sides:
            return f"Which side for {names[0]}, left or right?"
        return [(names[0],first)]
    if len(sides)==1 and sides[0].start()>matches[1].end():
        first = other[first]
    if len(sides)>1 and sides[0][1]==sides[1][1]:
        return "Which app should go on the left?"
    return [(names[0],first),(names[1],other[first])]


def name_key(value):
    value = re.sub(r"\b(?:underscore|dash|hyphen|dot)\b"," ",value.casefold())
    value = re.sub(r"\b(two|three|one)\b",lambda m: {"two":"2","three":"3","one":"1"}[m[1]],value)
    return re.sub(r"[^\w+#]|_", "", value.replace("plus plus","++"))


def nearby(name, paths, files=False):
    key = name_key(name)
    if not key:
        return []
    ranked = []
    for path in set(paths):
        options = [name_key(path.name)]
        if files:
            options.append(name_key(path.stem))
        score = max(SequenceMatcher(None,key,opt).ratio() for opt in options)
        if score == 1 or (len(key)>=5 and score >= .78):
            ranked.append((score,path))
    ranked.sort(key=lambda pair:(-pair[0], str(pair[1]).lower()))
    return [(score,path) for score,path in ranked if score >= ranked[0][0]-.07][:3]


def local_matches(name, files=False):
    from win32com.shell import shell, shellcon
    from core.workspace_interaction import workspace_manager
    desktop = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))
    roots = {desktop, Path.home()/"Downloads", *workspace_manager.get_standard_search_bases()}
    paths = []
    for root in roots:
        try:
            for entry in root.iterdir():
                if entry.name.startswith(".") or entry.is_symlink():
                    continue
                if files:
                    if entry.suffix.lower() not in {".txt",".md",".docx",".pdf",".xlsx",".csv",".pptx",".png",".jpg",".jpeg",".json",".py",".js",".html",".css",".ipynb"}:
                        continue
                    if entry.is_file():
                        paths.append(entry)
                elif entry.is_dir():
                    paths.append(entry)
        except OSError:
            continue
    return nearby(name,paths,files)


def open_match(path, kind):
    from core.workspace_interaction import workspace_manager
    if not path.exists() or not workspace_manager.is_safe_path(path)[0]:
        return "That local path is no longer available."
    if kind=="project":
        from core.mochi_modes import launch_project
        return launch_project(path)
    if path.is_file() and path.suffix.lower() in (".py",".js",".html",".css",".ipynb"):
        import subprocess
        subprocess.Popen(["notepad.exe",str(path)])
    else:
        os.startfile(str(path))
    return f"Requested {path.name}."


def suggest(name, kind, drafts):
    hits = local_matches(name,kind=="file")
    if not hits:
        return None
    if len(hits)==1 and hits[0][0]==1:
        return open_match(hits[0][1], kind)
    choices = [(f"{p.name} in {p.parent.name}",p) for _,p in hits]
    drafts.remember_choices(choices,lambda path:open_match(path,kind))
    return "Did you mean " + " or ".join(label for label,_ in choices) + "? Say Mochi, first, second, third or cancel."


def message_preview(text):
    """Keep contact names and text local until the user opens a compose view."""
    match = re.fullmatch(
        r"(?:(?:draft|compose|write|prepare) (?:an? )?)?"
        r"(?:(instagram|whats ?app) )?(email|message|dm)"
        r"(?: (?:to |for )?(.+?))?(?: (?:on|in) (instagram|whats ?app))?"
        r"(?: saying| that says| with text|:)\s+(.+)", text, re.I | re.S)
    if not match:
        return None
    from core.input_box_drafts import unquote
    channel, kind, recipient, platform, body = match.groups()
    service = (channel or platform or ("email" if kind.lower()=="email" else "")).replace(" ","").lower()
    if not service:
        return None
    recipient = (recipient or "").strip()
    if recipient.lower() in ("on instagram","on whatsapp","in instagram","in whatsapp"):
        recipient = ""
    return {"text":"Draft ready for review. Nothing sent.", "service":service,
            "recipient":recipient,"body":unquote(body)}
