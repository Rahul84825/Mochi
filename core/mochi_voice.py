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


class CompanionVoice(QObject):
    fallback = pyqtSignal(int, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.system = QTextToSpeech("sapi", self)
        self.system.setVolume(.65)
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
        self.enabled = MODELS[mode].exists()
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
        text = re.sub(r"\bChatGPT\b", "Chat G P T", text, flags=re.I)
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
                self._ensure_model()
                with sd.OutputStream(samplerate=self.model.config.sample_rate, channels=1,
                                     dtype="float32", latency="low") as stream:
                    for chunk in self.model.synthesize(text):
                        audio = chunk.audio_float_array * .65
                        # Slight pitch lift at the device's supported sample rate.
                        step = 1.055 if self.loaded == "female" else 1.04
                        audio = np.interp(np.arange(0,len(audio),step),np.arange(len(audio)),audio).astype("float32")
                        for i in range(0, len(audio), 1024):
                            if generation != self.generation:
                                stream.abort()
                                return
                            stream.write(audio[i:i+1024])
            except Exception:
                logging.exception("Local voice unavailable, using Windows speech")
                self.enabled = False
                self.fallback.emit(generation, text)
            finally:
                if generation == self.generation:
                    self.busy = False
