"""Discover visible landing surfaces without focusing, clicking or reading field values."""
import ctypes, comtypes
from ctypes.wintypes import RECT, DWORD
import os
import threading
import time
import win32gui
import win32process


def work_area(screen):
    """Follow the visible top edge of an auto-hiding bottom taskbar."""
    area = screen.availableGeometry()
    bounds = screen.geometry()
    ratio = screen.devicePixelRatio()
    try:
        tray = win32gui.FindWindow('Shell_TrayWnd',None)
        secondary = 0
        while tray:
            left,top,right,bottom = win32gui.GetWindowRect(tray)
            center = (left+right)/2
            edge = bounds.top()+bounds.height()*ratio
            if (bounds.left()<=center<bounds.left()+bounds.width()*ratio
                    and 2<=bottom-top<=bounds.height()*ratio/3 and top<=edge+2 and bottom>=edge):
                visible = max(0, round((edge-top)/ratio))
                area.setBottom(bounds.bottom()-visible-(2 if visible>3 else 0))
                break
            secondary = win32gui.FindWindowEx(0,secondary,'Shell_SecondaryTrayWnd',None)
            tray = secondary
    except (OSError,win32gui.error):
        pass
    return area


def field_top(left,top,right,bottom,containers):
    # Browser edit bounds often describe just the line of text inside a pill.
    matches=[y for x,y,r,b in containers
             if x<=left and right<=r and y<=top and b>=bottom
             and r-x<=right-left+360 and top-y<=32 and b-bottom<=32
             and abs((top-y)-(b-bottom))<=5]
    return min(matches,default=top)-2


def desktop_list():
    handles = []
    def find(hwnd, _):
        if win32gui.GetClassName(hwnd) in ('Progman', 'WorkerW'):
            view = win32gui.FindWindowEx(hwnd, 0, 'SHELLDLL_DefView', None)
            if view:
                handles.append(win32gui.FindWindowEx(view, 0, 'SysListView32', None))
        return True
    win32gui.EnumWindows(find, None)
    return next((h for h in handles if h), 0)


def windows():
    boxes = []
    def visit(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
                return True
            if win32process.GetWindowThreadProcessId(hwnd)[1] == os.getpid():
                return True
            if win32gui.GetClassName(hwnd) in ('Progman','WorkerW','Shell_TrayWnd','Shell_SecondaryTrayWnd'):
                return True
            style = win32gui.GetWindowLong(hwnd,-20)
            if style & 0x80000 and (style & 0x20 or win32gui.GetClassName(hwnd)=='CEF-OSC-WIDGET'):
                # Click-through layers and the NVIDIA HUD have no desktop surface.
                return True
            dwm = ctypes.windll.dwmapi.DwmGetWindowAttribute
            hidden = DWORD()
            dwm(hwnd,14,ctypes.byref(hidden),4)
            if hidden.value:
                return True
            box = RECT()
            if dwm(hwnd,9,ctypes.byref(box),ctypes.sizeof(box)):
                coords = win32gui.GetWindowRect(hwnd)
            else:
                coords = box.left,box.top,box.right,box.bottom
            if coords[2]>coords[0] and coords[3]>coords[1]:
                boxes.append((hwnd,*coords))
        except (win32gui.error,OSError):
            pass
        return True
    win32gui.EnumWindows(visit,None)
    return boxes


class Reader:
    def __init__(self):
        from comtypes.client import CreateObject, GetModule
        u = GetModule('UIAutomationCore.dll')
        self.api = CreateObject(u.CUIAutomation,interface=u.IUIAutomation)
        self.cache = self.api.CreateCacheRequest()
        for prop in (30003,30001,30022,30005,30011,30019):
            self.cache.AddProperty(prop)
        self.conditions = {}
        for desktop,types in [(True,[50007]),(False,[50004,50003,50000,50007,50019,50024,50025,50026,50030,50032,50033,50036])]:
            cond = self.api.CreatePropertyCondition(30003,types[0])
            for kind in types[1:]:
                cond = self.api.CreateOrCondition(cond,self.api.CreatePropertyCondition(30003,kind))
            self.conditions[desktop] = cond

    def scan(self, hwnd, desktop=False):
        if not hwnd:
            return []
        root = self.api.ElementFromHandle(hwnd)
        frame = root.CurrentBoundingRectangle
        elements = root.FindAllBuildCache(4,self.conditions[desktop],self.cache)
        result = []
        containers = []
        fields = []
        explorer = win32gui.GetClassName(hwnd) in ('CabinetWClass','ExploreWClass')
        youtube = 'youtube' in (win32gui.GetWindowText(hwnd) or '').lower()
        for i in range(min(1500,elements.Length)):
            el = elements.GetElement(i)
            if el.CachedIsOffscreen or el.CachedIsPassword:
                continue
            box = el.CachedBoundingRectangle
            l,t,r,b = box.left,box.top,box.right,box.bottom
            if r-l<36 or b-t<12:
                continue
            kind = el.CachedControlType
            label = '' if desktop else ((el.CachedName or '')[:90]+' '+(el.CachedAutomationId or '')).lower()
            if not desktop and kind in (50026,50033,50003) and 24<=b-t<=140:
                containers.append((l,t,r,b))
            if not desktop and not explorer and r-l >= .94*(frame.right-frame.left) and kind not in (50004,50003):
                continue
            if desktop or (explorer and kind==50007):
                role = 'icon'
            elif 'preview' in label and len(label)<100:
                role = 'preview'
            elif kind in (50026,50033) and youtube and r-l>400 and abs((r-l)/(b-t)-16/9)<.045:
                role='video'
            elif any(word in label for word in ('channel','server list','sidebar','navigation rail')):
                role = 'channel'
            elif any(word in label for word in ('video player','movie_player','youtube player','video-player')):
                role = 'video'
            elif kind in (50003,50004,50030) and r-l>=100:
                if 'address and search' in label or 'omnibox' in label:
                    continue
                role = 'search' if 'search' in label else 'message'
            elif any(word in label for word in ('ask anything','message chatgpt','prompt-textarea','send a message','type a message','send a follow-up','ask a follow-up')):
                role = 'message'
            elif kind in (50019,50007) and 65<=r-l<=500 and (l-frame.left<190 or frame.right-r<100):
                role = 'channel'
            elif kind in (50026,50033) and r-l>=150 and b-t>=65 and label.strip() and b-t>145:
                role = 'panel'
            else:
                continue
            if role in ('search','message'):
                fields.append((l,t,r,b,role))
            else:
                result.append((0 if desktop else hwnd,l,t,r,role))
        for l,t,r,b,role in fields:
            result.append((hwnd,l,field_top(l,t,r,b,containers),r,role))
        # Nested panels around a composer or player aren't separate ledges.
        targets = [(l,t,r) for _,l,t,r,role in result if role in ('message','video','search','preview')]
        return [item for item in result if item[4]!='panel' or not any(
            item[1]<r and item[3]>l and item[2]<t+45 for l,t,r in targets)]


class Surfaces:
    def __init__(self):
        self.entries = []
        self.icons = []
        self.focus = None
        self.busy = False
        self.next = self.next_icons = 0
        self.error = ''

    def refresh(self,force=False):
        now = time.monotonic()
        hwnd = win32gui.GetForegroundWindow()
        if self.busy or (not force and hwnd==self.focus and now<self.next):
            return
        if hwnd!=self.focus:
            self.entries = []
        self.focus = hwnd
        self.busy = True
        self.next = now+2.5
        def work():
            try:

                comtypes.CoInitializeEx(0)
                try:
                    reader = Reader()
                    if now>=self.next_icons or force or (hwnd and win32gui.GetClassName(hwnd) in ('WorkerW','Progman')):
                        self.icons = reader.scan(desktop_list(),True)
                        self.next_icons = now+12
                    self.entries = reader.scan(hwnd) if hwnd and win32gui.GetClassName(hwnd) not in ('Progman','WorkerW') else []

                    self.error = ''
                    del reader
                finally:
                    comtypes.CoUninitialize()
            except Exception as exc:
                self.error = str(exc)
                self.entries = []
            finally:
                self.busy = False
        threading.Thread(target=work,daemon=True).start()

    def visible(self,screen):
        area = work_area(screen)
        ratio = screen.devicePixelRatio()
        origin = screen.geometry()
        def x(px): return round(origin.x()+(px-origin.x())/ratio)
        def y(py): return round(origin.y()+(py-origin.y())/ratio)
        stack = windows()
        entries = self.entries if self.focus==win32gui.GetForegroundWindow() else []
        for owner,l,t,r,role in entries+self.icons+[(h,l,t,r,'window') for h,l,t,r,b in stack]:
            if not area.top()+(86 if role in ("message","search") else 96) <= y(t) <= area.bottom():
                continue
            segments = [(max(area.left(),x(l)),min(area.right(),x(r)))]
            for hwnd,left,top,right,bottom in stack:
                if hwnd==owner:
                    if not top<=t<bottom:
                        segments = []
                    break
                if top<=t<bottom:
                    parts = []
                    for a,b in segments:
                        if a<x(left): parts.append((a,min(b,x(left))))
                        if b>x(right): parts.append((max(a,x(right)),b))
                    segments = parts
            else:
                if owner: continue
            for a,b in segments:
                if b-a>=36:
                    yield a,y(t),b,role
