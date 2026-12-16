"""Offline regressions for Mochi's conversation and native landing rules."""
import unittest
from unittest.mock import patch
from PyQt6.QtCore import QRect
from core.mochi_chat import SmallTalk
from surfaces import Surfaces, work_area


class Screen:
    def geometry(self):
        return QRect(0, 0, 1536, 864)
    availableGeometry = geometry

    def devicePixelRatio(self):
        return 1.25


class CompanionChecks(unittest.TestCase):
    def test_chat_variants_and_replies(self):
        chat = SmallTalk()
        for phrase in ("How are you?", "How you are doing?", "What you are doing?",
                       "How's your day?", "How it's going to be?", "How is it going?",
                       "How are you doing?", "How have you been?", "What are you doing?",
                       "I am tired", "Thank you", "Good morning"):
            first = chat.reply(phrase)
            self.assertTrue(first, phrase)
            self.assertNotEqual(first,chat.reply(phrase),phrase)
        self.assertIsNone(chat.reply("jump"))
        self.assertIsNone(chat.reply("stand on the desktop folder"))

    def test_context(self):
        chat = SmallTalk()
        self.assertEqual(chat.reply('Knock knock'),"Who's there?")
        self.assertEqual(chat.reply('Lettuce'),'Lettuce who?')
        self.assertTrue(chat.reply('Lettuce in'))
        for word in ('joke','fact'):
            first = chat.reply('tell me a '+word)
            self.assertTrue(first)
            self.assertNotEqual(first,chat.reply('another one'))
            self.assertEqual(chat.topic, word)
        self.assertTrue(chat.reply("I'm bored"))
        self.assertTrue(chat.reply("yes please"))
        self.assertEqual(chat.topic,'joke')

    def test_repeated_calls_do_not_restart_portal(self):
        from companion import Companion
        from unittest.mock import Mock
        cat=Mock(state='idle')
        Companion.play(cat,'wake')
        self.assertEqual(cat.state,'idle')
        cat.state='hidden'
        Companion.play(cat,'wake')
        self.assertEqual(cat.state,'wake')
        start=cat.start
        Companion.play(cat,'wake')
        self.assertEqual(cat.start,start)

    def test_taskbar(self):
        with patch('win32gui.EnumWindows',lambda visit,arg:visit(1,arg)), patch('win32gui.GetClassName',return_value='Shell_TrayWnd'):
            for y in [1078,1020]:
                with patch('win32gui.GetWindowRect',return_value=(0,y,1920,y+60)):
                    self.assertEqual(work_area(Screen()).bottom()+1,813)

    def test_icons_and_occlusion(self):
        scene=Surfaces()
        scene.icons=[(0,0,237,94,'icon'),(0,95,585,189,'icon')]
        with patch('surfaces.work_area',return_value=Screen().geometry()),patch('surfaces.windows',return_value=[(1,0,150,100,350)]):
            self.assertEqual([s for s in scene.visible(Screen()) if s[3]=='icon'],[(76,468,151,'icon')])
