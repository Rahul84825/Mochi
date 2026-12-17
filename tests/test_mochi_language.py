from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from core.input_box_drafts import parse_request, draft_action
from core.mochi_assistant import Assistant, screen_summary
from core.mochi_language import layout, message_preview, nearby


class LanguageTests(unittest.TestCase):
    def test_chatgpt_destination(self):
        for text in ("Mochi, Type in ChatGPT for Hello.", "Type Hello. in ChatGPT",
                     "Type into Chat G P T saying Hello."):
            self.assertEqual(parse_request(text), ("chatgpt","Hello."))
            self.assertIsNone(draft_action(text))
        self.assertIsNone(parse_request("type in missing application Hello"))
        self.assertEqual(parse_request("Type here 'Brief and High Anime.'"), ("","Brief and High Anime."))

    def test_app_aliases(self):
        a = Assistant()
        a.warm()
        a.executor = Mock()
        a.executor.execute.return_value = {"message":"mocked"}
        for text, target in (("open brief","brave"),("open high anime","hianime"),("open H I anime","hianime")):
            self.assertEqual(a.route(text),"mocked")
            self.assertEqual(a.executor.execute.call_args.args[0]["target"].lower(),target)
        with patch.object(a.drafts,"_insert",return_value="checked") as insert:
            a.route("Mochi, Type in ChatGPT for Hello.")
            self.assertEqual(insert.call_args.args[:2], ("chatgpt","Hello."))

    def test_split(self):
        a = Assistant()
        a.warm()
        a.executor = Mock()
        a.executor.execute.return_value = {"message":"mocked"}
        self.assertIn("Which side",a.route("Mochi, can you split the ChatGPT?"))
        self.assertEqual(a.route("left"),"mocked")
        self.assertEqual(a.executor.execute.call_args.args[0]["placements"], [("chatgpt","left")])
        self.assertEqual(layout("split the screen on left side chatgpt and chrome on the right"),
                         [("chatgpt","left"),("chrome","right")])
        self.assertEqual(layout("split brief and integrity side by side"),
                         [("brave","left"),("antigravity","right")])
        self.assertIsNone(layout("type here split chrome and brave"))

    def test_local_candidates(self):
        folder = Path("basketball_Prediction")
        self.assertEqual(nearby("basketball prediction",[folder]),[(1,folder)])
        self.assertLess(nearby("basketball predition",[folder])[0][0],1)
        self.assertEqual(nearby("cat",[folder]),[])
        self.assertEqual(nearby("report dot pdf",[Path("report.pdf")],True)[0][0],1)

    def test_drafts(self):
        for text, service in [("Draft an email to Sam saying Hello.", "email"),
                              ("Message Sam on Instagram saying Hello.", "instagram"),
                              ("Draft a WhatsApp message to Sam saying Hello.", "whatsapp")]:
            draft = message_preview(text)
            self.assertEqual((draft["service"], draft["recipient"], draft["body"]),(service,"Sam","Hello."))
        self.assertIsNone(message_preview("type here message Sam on Instagram saying Hello."))

    def test_alert_first(self):
        self.assertTrue(screen_summary(Mock(window_title="App",extracted_text="Settings\nError loading project\nView")).startswith("App. Error"))
