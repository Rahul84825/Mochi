import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from core.mochi_voice import render_voice, spoken_text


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
