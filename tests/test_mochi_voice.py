import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from core.mochi_voice import render_voice, spoken_text, piper_text


class VoiceTest(unittest.TestCase):
    def test_speech_expands_am(self):
        for text in ("I'm listening.", "I\u2019m listening."):
            self.assertEqual(spoken_text(text), "I am listening.")
        self.assertEqual(spoken_text("I'm opening ChatGPT."), "I am opening Chat G P T.")
        self.assertEqual(spoken_text("Time to listen."), "Time to listen.")

    def test_playback_profiles_without_model_download(self):
        def synthesize(text, syn_config):
            self.assertGreater(syn_config.length_scale, 1)
            yield SimpleNamespace(audio_float_array=np.ones(1000, dtype="float32"))

        model = SimpleNamespace(synthesize=synthesize)
        config = SimpleNamespace(SynthesisConfig=SimpleNamespace)
        with patch.dict("sys.modules", {"piper.config": config}):
            female, male = [next(render_voice(model, mode, "Hi")) for mode in ("female", "male")]
        self.assertEqual(len(female), 1000)
        self.assertLessEqual(male.max(), .33)
        self.assertLess(male.max(), female.max())

    def test_stressed_vowels_only_in_speech(self):
        for text in ("I am listening.", "I\u2019m listening."):
            self.assertEqual(piper_text(spoken_text(text)), "[[\u02c8\u0251\u026a \u02c8\u00e6m]] listening.")
        self.assertEqual(piper_text("I admire this study."), "I admire this study.")

    def test_next_chunk_renders_during_playback(self):
        import threading
        from unittest.mock import MagicMock
        from core.mochi_voice import CompanionVoice

        rendering = threading.Event()
        def chunks(*args):
            yield np.ones(1024, dtype="float32")
            rendering.set()
            yield np.full(1024, 2, dtype="float32")

        audio = []
        def write(samples):
            if len(samples) == 1024:
                self.assertTrue(rendering.wait(2))
                audio.append(samples[0])

        voice = MagicMock()
        voice.lock = threading.Lock()
        voice.generation = 1
        voice.model.config.sample_rate = 22050
        with patch("core.mochi_voice.render_voice", chunks), patch("sounddevice.OutputStream") as stream:
            stream.return_value.__enter__.return_value.write.side_effect = write
            CompanionVoice._play(voice, 1, "First. Second.")
        voice.fallback.emit.assert_not_called()
        self.assertEqual(audio, [1, 2])
        self.assertFalse(voice.busy)
