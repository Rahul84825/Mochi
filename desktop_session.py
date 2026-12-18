"""Tray lifecycle for Mochi. No browser, HTTP server or microphone polling."""
import json
import logging
from pathlib import Path
import threading
import time

from PyQt6.QtCore import QObject, QProcess, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QDialog, QInputDialog, QLabel, QMenu,
                             QPushButton, QSystemTrayIcon, QVBoxLayout)
from listener import listener

ROOT = Path(__file__).resolve().parent


class DesktopSession(QObject):
    heard = pyqtSignal(str)
    completed = pyqtSignal(int, dict)

    def __init__(self, pet, dispatch):
        super().__init__(pet)
        self.pet = pet
        self.dispatch = dispatch
        self.dialog = None
        self.menu = QMenu()
        self.tray = QSystemTrayIcon(QIcon(str(ROOT/'detective.png')), self)
        self.tray.setContextMenu(self.menu)
        self.status = self.menu.addAction("Starting Mochi")
        self.status.setEnabled(False)
        self.menu.addAction("Call Mochi").triggered.connect(lambda: self.command("Hey Mochi"))
        self.menu.addAction("Type a command...").triggered.connect(self.prompt)
        self.mic = self.menu.addAction("Listen on this device")
        self.mic.setCheckable(True)
        self.mic.setChecked(True)
        self.mic.toggled.connect(self.listen)
        self.menu.addSeparator()
        self.menu.addAction("Quit Mochi").triggered.connect(QApplication.quit)
        self.tray.activated.connect(self.activated)
        self.tray.show()
        self.router = QProcess(self)
        self.router.readyReadStandardOutput.connect(self.read)
        self.router.errorOccurred.connect(lambda _: self.tray.showMessage("Mochi", "Could not run the Node.js command router."))
        self.router.finished.connect(lambda *_: self.listen(False))
        self.router.start("node", [str(ROOT/"desktop-router.mjs")])
        self.heard.connect(self.recognized)
        self.completed.connect(self.reply)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        QApplication.instance().aboutToQuit.connect(self.close)
        for key in (*pet.durations, "gate"):
            data = (ROOT/"assets"/"mochi-frames"/(key+".png")).read_bytes()
            pet.receive("sprite", key, data, time.monotonic())
        self.pet_event("overlay", "on")
        self.listen(True)

    def activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.command("Hey Mochi")

    def refresh(self):
        label = "Mochi | " + listener.status
        if self.status.text() != label:
            logging.warning("Desktop session | %s | router %s", label, self.router.state().name)
        self.status.setText(label)
        self.tray.setToolTip(label)
        if listener.status.startswith("Microphone") and self.mic.isChecked():
            self.tray.showMessage("Mochi", listener.status)
            self.mic.setChecked(False)

    def listen(self, enabled):
        listener.callback = self.heard.emit if enabled else None
        listener.poll("on" if enabled else "off")
        self.refresh()

    def close(self):
        self.listen(False)
        self.pet.voice.stop()
        self.tray.hide()
        self.router.closeWriteChannel()
        if not self.router.waitForFinished(500):
            self.router.kill()
            self.router.waitForFinished(500)

    def write(self, message):
        self.router.write((json.dumps(message)+"\n").encode())

    def recognized(self, text):
        if self.mic.isChecked():
            self.command(text, True)

    def command(self, text, voice=False):
        self.write(dict(text=text, voice=voice, state=self.pet.state))

    def prompt(self):
        text, ok = QInputDialog.getText(None, "Mochi", "What would you like to do?")
        if ok and text.strip():
            self.command(text.strip())

    def pet_event(self, kind, value):
        self.pet.receive("/"+kind, value, None, time.monotonic())

    def read(self):
        while self.router.canReadLine():
            msg = json.loads(bytes(self.router.readLine()))
            if "id" in msg:
                self.request(msg["id"], msg["path"], msg["body"])
            elif "action" in msg:
                self.pet_event("action", msg["action"])
                if msg["text"]:
                    self.pet.speak(msg["text"][:500])
            elif "voice" in msg:
                self.pet_event("voice", msg["voice"])
            elif "delay" in msg:
                self.pet_event("delay", msg["delay"])
            elif "details" in msg:
                self.show_details(msg["details"])
            elif "dismiss" in msg and self.dialog:
                self.dialog.close()
            elif "home" in msg:
                self.pet_event("overlay", "on")
            elif "guide" in msg:
                self.prompt()
            elif "hint" in msg:
                self.pet.cloud.set_reply(msg["hint"])
                self.pet.until = time.monotonic()+3

    def request(self, seq, path, body):
        def run():
            try:
                result = self.dispatch(path, body)
            except Exception:
                logging.exception("Mochi command failed")
                result = {"text": "That request failed. Please try again."}
            self.completed.emit(seq, result)
        threading.Thread(target=run, daemon=True).start()

    def reply(self, seq, result):
        if seq:
            self.write(dict(id=seq, result=result))
        else:
            self.pet.speak(result["text"])

    def show_details(self, result):
        if self.dialog:
            self.dialog.close()
        dialog = self.dialog = QDialog()
        dialog.setWindowTitle("Mochi")
        layout = QVBoxLayout(dialog)
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setWordWrap(True)
        label.setMinimumWidth(380)
        label.setText("\n".join(str(result[k]) for k in
                    ("text", "command", "action", "target", "recipient", "body") if result.get(k)))
        layout.addWidget(label)
        if result.get("preview"):
            pic = QLabel()
            pic.setPixmap(QPixmap(str(ROOT/result["preview"])).scaledToWidth(400))
            layout.addWidget(pic)
        close = QPushButton("Close")
        close.setDefault(True)
        close.clicked.connect(dialog.close)
        layout.addWidget(close)
        if result.get("review"):
            run = QPushButton("Run once")
            run.setAutoDefault(False)
            def approve():
                run.setEnabled(False)
                dialog.accept()
                self.request(0, "approve", result["review"])
            run.clicked.connect(approve)
            layout.addWidget(run)
        if result.get("service"):
            copy = QPushButton("Copy draft")
            copy.clicked.connect(lambda: QApplication.clipboard().setText(result["body"]))
            layout.addWidget(copy)
        if result.get("preview"):
            for choice in ("Apply wallpaper", "Another one", "Cancel"):
                button = QPushButton(choice)
                button.clicked.connect(lambda _, c=choice: self.command(c))
                layout.addWidget(button)
        dialog.rejected.connect(lambda: self.write({"dismiss": True}))
        dialog.show()
