"""Optional local neural voice. Render and play away from the Qt thread."""
import json
import logging
import os
from pathlib import Path
import re
import sys
import threading

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtTextToSpeech import QTextToSpeech

ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "Mochi" / "voice"
MODELS = {"female": ROOT / "en_US-amy-medium.onnx",
          "male": ROOT / "en_US-ryan-medium.onnx"}


def load_voice(mode="female"):
    model_path = MODELS[mode]
    if str(ROOT/"lib") not in sys.path:
        sys.path.append(str(ROOT/"lib"))
    from piper import PiperVoice
    from piper.config import PiperConfig
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
    config = PiperConfig.from_dict(json.loads(Path(str(model_path)+".json").read_text(encoding="utf8")))
    return PiperVoice(session=session, config=config)


GAIN = {"female": .52, "male": .31}


def spoken_text(text):
    # Keep the UI wording intact but give the vowel in "am" room to sound.
    text = re.sub(r"\bi['\u2019]m\b", "I am", text, flags=re.I)
    return re.sub(r"\bChatGPT\b", "Chat G P T", text, flags=re.I)


def piper_text(text):
    # eSpeak joins "I am" into a single reduced vowel sequence. Give each
    # word its own stress and an open vowel for the two bundled US voices.
    return re.sub(r"\bi\s+am\b", "[[\u02c8\u0251\u026a \u02c8\u00e6m]]", text, flags=re.I)


def render_voice(model, mode, text):
    import numpy as np
    from piper.config import SynthesisConfig

    settings = SynthesisConfig(length_scale=1.04 if mode == "female" else 1.12,
                               noise_scale=.52, noise_w_scale=.55)
    for chunk in model.synthesize(piper_text(text), syn_config=settings):
        audio = chunk.audio_float_array * GAIN[mode]
        if mode == "male":
            # Retain the slight pitch lift, with a slower underlying cadence.
            audio = np.interp(np.arange(0, len(audio), 1.04),
                              np.arange(len(audio)), audio).astype("float32")
        yield audio


class CompanionVoice(QObject):
    fallback = pyqtSignal(int, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.system = QTextToSpeech("sapi", self)
        self.system.setVolume(GAIN["female"])
        self.system.setRate(-.04)
        self.fallback.connect(self._fallback)
        self.generation = 0
        self.busy = False
        self.lock = threading.Lock()
        self.model = None
        self.mode = 'female'
        self.loaded = None
        self.enabled = MODELS[self.mode].exists() and os.getenv("MOCHI_VOICE") != "system"

        if self.enabled:
            threading.Thread(target=self._warm, daemon=True).start()

    def select(self, mode):
        self.stop()
        self.mode = mode
        self.system.setVolume(GAIN[mode])
        self.system.setRate(-.08 if mode == "male" else -.04)
        self.enabled = MODELS[mode].exists() and os.getenv("MOCHI_VOICE") != "system"
        if not self.enabled:
            from PyQt6.QtTextToSpeech import QVoice
            gender = QVoice.Gender.Female if mode == "female" else QVoice.Gender.Male
            for voice in self.system.availableVoices():
                if voice.gender() == gender:
                    self.system.setVoice(voice)
                    break

    def _ensure_model(self):
        mode = self.mode
        if self.loaded != mode:
            self.model = load_voice(mode)
            self.loaded = mode

    def _warm(self):
        with self.lock:
            try:
                self._ensure_model()
            except Exception:
                logging.exception("Could not preload the local voice")

    def _fallback(self, generation, text):
        if self.generation == generation:
            self.system.say(text)

    def speaking(self):
        return self.busy or self.system.state() == QTextToSpeech.State.Speaking

    def stop(self):
        self.generation += 1
        self.system.stop()
        self.busy = False

    def say(self, text):
        text = spoken_text(text)
        if not self.enabled:
            self.system.say(text)
            return
        self.busy = True
        threading.Thread(target=self._play, args=(self.generation, text), daemon=True).start()

    def _play(self, generation, text):
        with self.lock:
            if generation != self.generation:
                return
            try:
                import sounddevice as sd
                import numpy as np
                from concurrent.futures import ThreadPoolExecutor
                self._ensure_model()
                chunks = render_voice(self.model, self.loaded, text)
                first = next(chunks, None)
                if first is None or generation != self.generation:
                    return
                # Synthesize the next sentence while the device plays this one.
                with ThreadPoolExecutor(max_workers=1) as producer, sd.OutputStream(samplerate=self.model.config.sample_rate, channels=1,
                                     dtype="float32") as stream:
                    # Give sleeping audio devices a short runway before the first consonant.
                    pad = np.zeros(self.model.config.sample_rate // 10, dtype="float32")
                    stream.write(pad)
                    audio = first
                    while audio is not None:
                        following = producer.submit(next, chunks, None)
                        for i in range(0, len(audio), 1024):
                            if generation != self.generation:
                                stream.abort()
                                return
                            stream.write(audio[i:i+1024])
                        audio = following.result()
                    stream.write(pad)
            except Exception:
                logging.exception("Local voice unavailable, using Windows speech")
                self.enabled = False
                self.fallback.emit(generation, text)
            finally:
                if generation == self.generation:
                    self.busy = False
