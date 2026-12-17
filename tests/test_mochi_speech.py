import json
import unittest
from unittest.mock import Mock, patch
from core.mochi_chat import SmallTalk, normalize_chat
from core.mochi_local_chat import LocalChat


class SpeechVariants(unittest.TestCase):
    def test_bored(self):
        chat=SmallTalk()
        for phrase in ("I'm feeling bored","I am feeling a little bored today","I feel so bored",
                       "I'm Feeling Board", "Uh, actually I am getting bored yaar", "I feel a bit bored today"):
            with self.subTest(phrase=phrase):
                self.assertTrue(chat.reply(phrase))
                self.assertEqual(chat.topic,"offer")
                self.assertTrue(chat.reply("yes"))
                self.assertEqual(chat.topic,"joke")

    def test_day(self):
        for phrase in ("How's your day?", "How was your day?", "How is your day?",
                       "Hey Mochi, how has your day been so far?",
                       "How's your day going so far?", "How is ur day going till now?",
                       "So basically how did your day go?", "How's you day?"):
            with self.subTest(phrase=phrase):
                self.assertEqual(normalize_chat(phrase),"how is your day")
                self.assertTrue(SmallTalk().reply(phrase))

    def test_dont_guess_a_feeling(self):
        for phrase in ("I am not bored","I'm on board","type I feel bored", "write about your day",
                       "How was your day trip?", "I bought a board"):
            self.assertIsNone(SmallTalk().reply(phrase))

    def test_context_and_stream(self):
        chat=LocalChat()
        self.addCleanup(chat.close)
        chat.remember("I'm feeling bored","How about a game?")
        chunks=["Try a 2.5 minute walk.", " Then stretch.", " Unneeded sentence."]
        response=Mock()
        response.iter_lines.return_value=[
            b'data: '+json.dumps({"choices":[{"delta":{"content":s}}]}).encode() for s in chunks]
        with patch.object(chat,"_start"),patch.object(chat.http,"post") as post:
            chat.url="http://127.0.0.1:0"
            post.return_value.__enter__.return_value=response
            self.assertEqual(chat.answer("Something active instead?"),''.join(chunks[:2]))
            self.assertEqual(post.call_args.kwargs["json"]["messages"][-2]["content"],"How about a game?")

    def test_no_model(self):
        chat=LocalChat()
        with patch.object(chat,"_start",side_effect=FileNotFoundError):
            self.assertIsNone(chat.answer("A test question"))
        self.assertTrue(SmallTalk().reply("What are you doing?"))
