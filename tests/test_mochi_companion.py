"""Offline regressions for Mochi's conversation and native landing rules."""
import unittest
from unittest.mock import patch
from PyQt6.QtCore import QRect
from core.mochi_chat import SmallTalk
from surfaces import Surfaces, work_area, field_top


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

    def test_sleep_survives_motion_until_wake(self):
        from companion import Companion
        from unittest.mock import Mock
        cat=Mock(state='nap')
        for action in ('carry','fall','land','climb','inspect','idle','hide'):
            Companion.play(cat,action)
            self.assertEqual(cat.state,'nap')
        Companion.play(cat,'wake')
        self.assertEqual(cat.state,'idle')

    def test_compact_popup(self):
        from PyQt6.QtWidgets import QApplication
        from companion import ReplyBubble
        app=QApplication.instance() or QApplication([])
        bubble=ReplyBubble()
        bubble.set_reply("A very long answer with several words "*10)
        self.assertEqual(len(bubble.lines),3)
        self.assertLessEqual(bubble.width(),216)
        self.assertTrue(bubble.lines[-1].endswith("\u2026"))
        image=bubble.grab().toImage()
        self.assertEqual(image.pixelColor(10,10).alpha(),255)
        self.assertGreater(image.pixelColor(10,10).lightness(),220)
        bubble.set_reply("Nice opening! My move is pawn from e7 to e5.")
        self.assertEqual(bubble.lines,["Pawn from e7 to e5."])

    def test_taskbar(self):
        with patch('win32gui.FindWindow',return_value=1):
            for y,floor in [(1078,862),(1050,838),(1020,814)]:
                with patch('win32gui.GetWindowRect',return_value=(0,y,1920,y+60)):
                    self.assertEqual(work_area(Screen()).bottom()+1,floor)

    def test_taskbar_motion(self):
        from companion import Companion
        from unittest.mock import Mock
        cat=Mock(anchor=None,drop=None,travel=None,falling=False,rising=None,
                 floor_y=754,support='floor')
        cat.y.return_value=754
        cat.move.side_effect=lambda x,y:setattr(cat.y,'return_value',y)
        with patch('companion.work_area') as area:
            area.return_value=QRect(0,0,1536,838)
            Companion.follow_taskbar(cat,1)
            cat.play.assert_called_with('climb')
            self.assertLessEqual(cat.y()+108,838)
            area.return_value=QRect(0,0,1536,814)
            Companion.follow_taskbar(cat,1.31)
            self.assertEqual(cat.y()+108,814)
            area.return_value=QRect(0,0,1536,862)
            Companion.follow_taskbar(cat,2)
            cat.play.assert_called_with('fall')
            self.assertEqual(cat.falling,(706,754,2))

    def test_search_outer_edge(self):
        self.assertEqual(field_top(574,129,1188,159,
            [(508,119,1308,169),(0,0,1920,1080)]),117)

    def test_icons_and_occlusion(self):
        scene=Surfaces()
        scene.icons=[(0,0,237,94,'icon'),(0,95,585,189,'icon')]
        with patch('surfaces.work_area',return_value=Screen().geometry()),patch('surfaces.windows',return_value=[(1,0,150,100,350)]):
            self.assertEqual([s for s in scene.visible(Screen()) if s[3]=='icon'],[(76,468,151,'icon')])
