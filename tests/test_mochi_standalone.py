"""Exercise the Qt and Node path with no HTTP server or real microphone."""
import os
import queue
import shutil
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32" and shutil.which("node"), "Windows and Node required")
class StandaloneTest(unittest.TestCase):
    def test_session(self):
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtTest import QTest
        from mochi import TIMES, Companion, listener, dispatch
        from desktop_session import DesktopSession
        app = QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        with patch.object(listener, "listen"), patch.dict(os.environ, {"MOCHI_VOICE": "system"}):
            pet = Companion(queue.Queue(), TIMES)
            pet.sound = False
            pet.surfaces.refresh = lambda *args: None
            session = DesktopSession(pet, dispatch)
            def wait_until(condition):
                for _ in range(200):
                    QTest.qWait(20)
                    if condition():
                        return
                self.fail(f"State {pet.state}, router {session.router.readAllStandardError().data()}")
            try:
                self.assertEqual(listener.until, float("inf"))
                self.assertTrue(all(not frames[0].isNull() for frames in pet.frames.values()))
                listener.callback("Mochi, undergo")
                wait_until(lambda: pet.state == "hidden" and not pet.isVisible())
                listener.callback("Hey Mochi")
                wait_until(lambda: pet.state == "wake" and pet.isVisible())
                listener.callback("Mochi, take a nap")
                wait_until(lambda: pet.state == "nap")
                listener.callback("jump")
                QTest.qWait(150)
                self.assertEqual(pet.state, "nap")
                listener.callback("Mochi")
                wait_until(lambda: pet.state == "idle")
                listener.callback("Mochi, jump")
                wait_until(lambda: pet.state == "jump")
                with patch.object(pet, "speak") as speak:
                    listener.callback("Mochi, how are you?")
                    wait_until(lambda: speak.called)
                    self.assertTrue(speak.call_args.args[0])
                session.mic.setChecked(False)
                self.assertIsNone(listener.callback)
                self.assertEqual(listener.until, 0)
            finally:
                session.close()
                pet.timer.stop()
                pet.hide()
                pet.cloud.hide()
                pet.deleteLater()
                app.processEvents()
