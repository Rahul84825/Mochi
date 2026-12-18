"""Small non-activating desktop sprite. Only the cat accepts mouse input."""
import math
import random
import re
from listener import listener
import time

import psutil
import win32gui
import win32process
from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QPainter, QPen, QPixmap
from core.mochi_voice import CompanionVoice
from PyQt6.QtWidgets import QApplication, QWidget

FLAGS = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)


from surfaces import Surfaces, work_area
from PyQt6.QtGui import QFont, QTextLayout


class ReplyBubble(QWidget):
    """Paint the entire popup, including the opaque backing on Windows."""
    def __init__(self):
        super().__init__(None, FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        font = QFont("Segoe UI")
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        self.lines = []

    def set_reply(self, text):
        text = " ".join(text.split())
        # Keep the useful move even when the opening commentary is long.
        move = re.search(r"\bMy move is .+", text)
        if move:
            text = move.group().removeprefix("My move is ")
            text = text[0].upper()+text[1:]
        elif len(text) > 78:
            first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
            if len(first) >= 12:
                text = first
        metrics = self.fontMetrics()
        layout = QTextLayout(text, self.font())
        layout.beginLayout()
        self.lines = []
        for row in range(3):
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(192)
            rest = text[line.textStart():]
            part = rest if row == 2 else rest[:line.textLength()]
            visible = metrics.elidedText(part.strip(), Qt.TextElideMode.ElideRight, 192)
            if visible.endswith("\u2026") and " " in visible:
                visible = visible.rsplit(" ",1)[0].rstrip(".,:;") + "\u2026"
            self.lines.append(visible)
        layout.endLayout()
        self.resize(max([54]+[metrics.horizontalAdvance(t) for t in self.lines])+24,
                    metrics.lineSpacing()*len(self.lines)+16)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#38716e"), 1.5))
        painter.setBrush(QColor("#fffaf0"))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1), 13, 13)
        painter.setPen(QColor("#102338"))
        height = self.fontMetrics().lineSpacing()
        for i, line in enumerate(self.lines):
            painter.drawText(QRect(5,8+i*height,self.width()-10,height),
                             Qt.AlignmentFlag.AlignCenter, line)


class Portal(QWidget):
    def __init__(self):
        super().__init__(None, FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.resize(196,174)
        self.hot = False
        self.frames = []

    def paintEvent(self, event):
        if self.frames:
            painter = QPainter(self)
            index = int(time.monotonic()*12)%12 + (12 if self.hot else 0)
            painter.drawPixmap(self.rect(),self.frames[index])


class Companion(QWidget):
    def __init__(self, events, durations):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Mochi companion")
        self.resize(144, 129)
        self.events = events
        self.durations = durations
        self.frames = {}
        self.enabled = False
        self.timeout = 150
        self.sound = True
        self.voice = CompanionVoice(self)
        self.gate = Portal()
        self.cloud = ReplyBubble()
        self.until = 0
        self.check_floor = self.check_taskbar = 0
        self.falling = False
        self.anchor = None
        self.dragging = False
        self.drop = None
        self.surfaces = Surfaces()
        self.travel = None
        self.next_idle = time.monotonic()+32
        self.turn = 0
        self.manual = False
        self.support = None
        self.floor_y = None
        self.rising = None
        self.pending = None
        self.check_at = 0
        self.state = "hidden"
        self.frame = 0
        self.last = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(80)

    def play(self, key):
        # Physics can still move the window while the pose stays asleep.
        if self.state == 'nap' and key not in ('wake', 'hidden'):
            return
        if key=='wake' and self.state not in ('hidden','hide'):
            if self.state=='wake':
                return
            key='idle'
        if key == 'run':
            self.stride = 220
            self.walk_start = self.x()
            self.direction = 1 if self.x()+72 < work_area(self.screen()).center().x() else -1
        self.start = time.monotonic()
        self.state = key
        self.frame = 0
        self.update()

    def speak(self, text):
        self.cloud.set_reply(text)
        self.until = time.monotonic()+3+len(self.cloud.lines)
        if self.sound:
            self.voice.stop()
            listener.silent_until = time.monotonic()+.45
            self.voice.say(text)

    def perch(self,now,requested=None):
        self.surfaces.refresh()
        # Pick a real control in the foreground app, never a guessed screen position.
        ranks = {'search':1,'message':2,'preview':3,'video':4,'channel':5,'icon':6}
        candidates = []
        for left,top,right,role in self.surfaces.visible(self.screen()):
            if role not in ranks or (requested and role!=requested):
                continue
            if role=='channel' and right-left>480:
                continue
            # Keep the center of a search field and its cursor unobstructed.
            center = (left+right)//2
            if role=='search' and right-left>200:
                center = right-65 if self.x()+72>center else left+65
            dest = QPoint(center-72,top-108)
            dist = (dest-self.pos()).manhattanLength()
            if (dist<12 and not requested) or (role=='channel' and dest.y()>self.y() and self.support=='channel'):
                continue
            candidates.append((ranks[role],dist,dest,role))
        if not candidates:
            return False
        _,dist,dest,role = min(candidates,key=lambda e:e[:2])
        self.play('climb')
        self.travel = self.pos(),dest,now,min(1.35,.52+dist/1450),role
        return True

    def rest(self,now):
        if self.state!='idle' or now<self.next_idle or now-self.last<30:
            return
        self.next_idle = now+42
        self.turn += 1
        if self.turn%2==1 and not self.manual and self.perch(now):
            return
        if self.turn%3==0:
            x = self.x()+72
            for left,top,right,role in self.surfaces.visible(self.screen()):
                if abs(top-self.y()-108)<=3 and left+18<=x<=right-18 and right-left>145:
                    self.play("run")
                    self.direction = 1 if right-x>x-left else -1
                    self.stride = min(110,max(right-x,x-left)-23)
                    return
        self.play('scratch')

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.drop is None:
            self.falling = False
            self.rising = None
            self.pending = None
            self.travel = None
            self.surfaces.refresh(True)
            self.cloud.hide()
            self.until = 0
            self.anchor = event.globalPosition().toPoint()
            self.return_pos = self.pos()
            self.offset = self.anchor - self.pos()
            self.last = time.monotonic()
            self.grabMouse()

    def mouseMoveEvent(self, event):
        if self.anchor is None:
            return
        pos = event.globalPosition().toPoint()
        if not self.dragging:
            if (pos - self.anchor).manhattanLength() < 5:
                return
            self.dragging = True
            self.play("carry")
        screen = QApplication.screenAt(pos) or self.screen()
        area = work_area(screen)
        gate = self.gate
        gate.move(area.left()+12,area.bottom()-125)
        dest = pos-self.offset
        # Releasing on the icon itself should work regardless of where the cat was grabbed.
        self.icon_target = next(((l,y,r) for l,y,r,role in self.surfaces.visible(screen)
                                 if role=='icon' and l-3<=pos.x()<=r+3 and y-12<=pos.y()<=y+56),None)
        if self.state == 'nap':
            gate.hot = False
            gate.hide()
            self.move(dest)
            return
        gate.hot = not self.icon_target and abs(dest.x()+72-gate.x()-98)<=74 and gate.y()-62<=dest.y()+70<=gate.y()+100
        if gate.hot and dest.y()+108 < gate.y()+64:
            # A desktop file directly below the paws wins over a distant portal.
            gate.hot = not any(role=='icon' and l<=dest.x()+72<=r and dest.y()+83<=y<gate.y()+76
                               for l,y,r,role in self.surfaces.visible(screen))
        if gate.hot:
            dest.setY(min(dest.y(),gate.y()+87-110))
        if not gate.isVisible():
            gate.show()
            self.raise_()
        self.move(dest)

    def clear_drag(self):
        self.anchor = None
        self.dragging = False
        self.releaseMouse()
        self.gate.hide()

    def mouseReleaseEvent(self, event):
        if self.anchor is None or event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.globalPosition().toPoint()
        if self.dragging:
            self.mouseMoveEvent(event)
        gate = self.gate if self.gate.isVisible() and self.gate.hot else None
        was_dragging = self.dragging
        self.anchor = None
        self.dragging = False
        self.releaseMouse()
        self.last = time.monotonic()
        if gate:
            gate.hot = True
            gate.show()
            self.drop = (gate, self.pos(), self.last)
            self.speak("Going undercover.")
            self.until = 0
        elif was_dragging:
            self.manual = True
            self.gate.hide()
            bounds = work_area(QApplication.screenAt(pos) or self.screen())
            self.move(max(bounds.left()-20, min(self.x(), bounds.right()-120)),
                      max(bounds.top()-12, min(self.y(), bounds.bottom()-108)))
            if self.icon_target:
                left,top,right=self.icon_target
                self.move((left+right)//2-72,top-108)
                self.support='icon'
                self.play("land")
            else:
                self.gravity(self.last)
            self.check_floor = self.last+.25
        elif self.state != "nap":
            self.play("inspect")
            self.speak("Detective Mochi, at your service.")

    def gravity(self,now):
        screen = self.screen()
        x,feet = self.x()+72,self.y()+108
        tops = [(work_area(screen).bottom()+1,'floor',x)]
        for l,y,r,role in self.surfaces.visible(screen):
            margin = 20 if self.state=='carry' else 0
            snap = 27 if margin and role!='panel' else 3
            if l+17-margin<=x<=r-17+margin and feet-snap<=y:
                tops.append((y,role,max(l+17,min(x,r-17))))
        y,self.support,cx = min(tops,key=lambda i:i[0])
        target = y-108
        if cx!=x or target<self.y():
            self.move(cx-72,min(target,self.y()))
        if target > self.y()+2:
            self.falling = (self.y(),target,now)
            self.play("fall")
        elif self.state == "carry":
            self.play("land")

    def follow_taskbar(self,now):
        floor = work_area(self.screen()).bottom()-107
        previous,self.floor_y = self.floor_y,floor
        if self.anchor or self.drop or self.travel:
            return
        if self.falling:
            y,dest,started = self.falling
            if dest>floor or self.support=='floor':
                self.falling = y,floor,started
            return
        if self.rising:
            start=self.rising
            if floor>previous:
                self.rising=None
                self.falling=self.y(),floor,now
                self.play('fall')
                return
            progress=min(1,(now-start)/.3)
            # A short arc clears the moving edge before the paws settle.
            self.move(self.x(),floor-round(10*math.sin(math.pi*progress)))
            if progress>=1:
                self.rising=None
                self.play('land')
            return
        if self.y()>floor+1:
            self.support='floor'
            self.rising=now
            self.move(self.x(),floor-2)
            self.play('climb')
        elif (previous is not None and floor>previous and abs(self.y()-previous)<=3
              and self.support=='floor'):
            self.falling=self.y(),floor,now
            self.play('fall')

    def cancel_drop(self):
        if self.drop:
            self.drop[0].hide()
            self.move(self.return_pos)
            self.drop = None

    def receive(self, kind, key, data, now):
        if kind == "sprite":
            sheet = QPixmap()
            if sheet.loadFromData(data, "PNG"):
                if key == "gate":
                    self.gate.frames = [sheet.copy(i*112,0,112,100) for i in range(24)]
                    return
                self.frames[key] = [sheet.copy(i*112, 0, 112, 100).scaled(self.size()) for i in range(24)]
        elif kind == "/voice":
            if key in ("male", "female"):
                self.voice.select(key)
                return
            self.sound = key == "on"
            if not self.sound:
                self.voice.stop()
        elif kind == "/say":
            self.speak(key)
        elif kind == "/delay":
            self.timeout = int(key)
            self.last = now
        elif kind == "/overlay":
            self.falling = False
            self.rising = None
            self.clear_drag()
            self.cancel_drop()
            self.travel = None
            self.manual = False
            self.pending = None
            self.turn = 0
            self.next_idle = now+32
            self.enabled = key == "on"
            self.last = now
            if self.enabled:
                area = work_area(QApplication.screenAt(QCursor.pos()) or self.screen())
                self.support="floor"
                self.floor_y=area.bottom()-107
                self.move(area.right()-180,self.floor_y)
                self.play("idle")
            else:
                self.play('hidden')
                self.hide()
        elif self.enabled and key == 'hide':
            if self.state in ('nap', 'hide', 'hidden'):
                return
            self.clear_drag()
            self.cancel_drop()
            self.falling = False
            self.travel = self.rising = self.pending = None
            self.until = 0
            self.play('hide')
        elif self.enabled and key in ('nap', 'wake'):
            if key == 'wake' and self.state in ('hidden', 'hide'):
                area = work_area(QApplication.screenAt(QCursor.pos()) or self.screen())
                self.support = None
                self.manual = self.falling = False
                self.floor_y = area.bottom()-107
                self.move(area.left()+random.randint(0, max(0, area.width()-self.width())),
                          area.top()+random.randint(0, max(0, area.height()-self.height())))
                self.check_floor = 0
                self.next_idle = now+32
            self.cancel_drop()
            self.last = now
            self.travel = self.rising = self.pending = None
            if key == 'nap':
                self.gate.hide()
                self.gate.hot = False
            self.play(key)
        elif self.enabled and self.anchor is None and self.state != 'nap':
            self.cancel_drop()
            self.last = now
            self.travel = None
            self.rising = None
            if key in ('search','message','preview','video','channel','icon','climb'):
                self.falling = False
                self.manual = True
                if not self.perch(now,None if key=='climb' else key):
                    self.play("idle")
                    self.speak("I can't find a visible ledge there.")
                return
            if not self.falling:
                self.play(key)
            else:
                self.pending = key

    def tick(self):
        now = time.monotonic()
        if self.voice.speaking():
            listener.silent_until = now+.35
        while not self.events.empty():
            self.receive(*self.events.get_nowait(), now)
        if self.enabled and now < self.until and self.state != 'hidden' and not self.dragging:
            area = work_area(self.screen())
            self.cloud.move(max(area.left(),min(area.right()-self.cloud.width(),self.x()+72-self.cloud.width()//2)),
                            max(area.top(),self.y()-self.cloud.height()))
            if self.y()<area.top()+self.cloud.height():
                self.cloud.move(self.cloud.x(), min(area.bottom()-self.cloud.height(), self.y()+116))
            if not self.cloud.isVisible():
                self.cloud.show()
        else:
            self.cloud.hide()
        if not self.enabled or self.state == "hidden":
            self.timer.setInterval(70)
            self.hide()
            return
        # The floor and taskbar don't need a continuous accessibility scan.
        if (self.support != "floor" or self.dragging or self.state == "run"
                or self.surfaces.focus != win32gui.GetForegroundWindow()
                or self.next_idle-3 <= now <= self.next_idle):
            self.surfaces.refresh()
        if self.state not in ("wake", "hide") and (now>=self.check_taskbar or self.rising or self.falling):
            self.check_taskbar=now+.04
            self.follow_taskbar(now)
        moving=self.drop or self.falling or self.rising or self.travel or self.state=="run"
        delay=16 if moving else 40 if self.state=="idle" else 32
        if self.timer.interval()!=delay:
            self.timer.setInterval(delay)
        if self.drop:
            gate, origin, started = self.drop
            distance = gate.y()+87-origin.y()
            fraction = min(1, (now-started)/math.sqrt(distance/1650))
            self.move(round(origin.x()+(gate.x()+26-origin.x())*min(1,fraction*3)),
                      round(origin.y()+distance*fraction**2))
            gate.update()
            self.update()
            if fraction >= 1:
                self.cancel_drop()
                self.hide()
                self.move(self.return_pos)
                self.play("hidden")
            return
        if self.dragging:
            self.gate.update()
        elif self.rising:
            pass
        elif self.travel:
            origin,dest,started,duration,role = self.travel
            f = min(1,(now-started)/duration)
            self.move(origin+(dest-origin)*(f*f*(3-2*f))-QPoint(0,round(46*math.sin(math.pi*f))))
            if f>=1:
                self.travel = None
                self.support = role
                self.play("land")
        elif self.falling:
            y,target,started = self.falling
            self.move(self.x(),min(target,round(y+1650*(now-started)**2)))
            if self.y() >= target:
                self.falling = False
                self.play(getattr(self,'pending',None) or "land")
                self.pending = None
        elif self.anchor is None:
            if self.state == "run":
                self.move(self.walk_start+self.direction*round(self.stride*min(now-self.start,2)/2),self.y())
            if now >= self.check_floor and self.state in ("idle","run","nap"):
                self.check_floor = now+(.1 if self.state=="run" else .4)
                if self.y()+108 < work_area(self.screen()).bottom():
                    self.gravity(now)
            self.rest(now)
            if self.timeout and now-self.last >= self.timeout and self.state not in ("hide", "nap"):
                self.play("hide")
        elapsed = max(0, now-self.start)
        duration = self.durations[self.state]
        if duration and elapsed >= duration:
            if self.state == "hide":
                self.hide()
                self.play("hidden")
                return
            self.play("idle")
            elapsed = 0
        if self.state not in self.frames:
            return
        if self.state == "nap" and self.dragging:
            index = int(elapsed * 12) % 24
        elif self.state in ("idle","nap"):
            index = 0
        elif self.state in ("land", "jump", "wake", "portal", "hide"):
            index = min(23, int(elapsed / duration * 24))
        else:
            index = int(elapsed * 12) % 24
        if index != self.frame:
            self.frame = index
            self.update()
        if not self.isVisible():
            self.show()

    def paintEvent(self, event):
        if self.state not in self.frames:
            return
        painter = QPainter(self)
        if self.drop:
            painter.setClipRect(0,0,self.width(),max(0,self.gate.y()+87-self.y()))
        if self.state=="run" and self.direction<0:
            painter.translate(self.width(),0)
            painter.scale(-1,1)
        # Near the top of the display fit the hat without moving the feet into the field.
        room = self.y()+108-self.screen().geometry().top()
        if 0<room<104:
            painter.translate(72,108)
            painter.scale(room/104,room/104)
            painter.translate(-72,-108)
        key = "sleepCarry" if self.dragging and self.state == "nap" and "sleepCarry" in self.frames else self.state
        painter.drawPixmap(0, 0, self.frames[key][self.frame])
