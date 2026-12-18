"""Local wake listening for desktop or preview sessions. No recording is written to disk."""
import os
import threading
import queue
import time

class Listener:
    def __init__(self):
        self.lock = threading.Lock()
        self.results = queue.Queue(8)
        self.until = self.silent_until = 0
        self.thread = None
        self.callback = None
        self.status = 'Off'

    def poll(self, value):
        with self.lock:
            if value == 'off':
                self.until = 0
                self.status = 'Off'
                while not self.results.empty():
                    self.results.get_nowait()
            elif value == 'on':
                self.until = float("inf") if self.callback else time.monotonic()+100
                while not self.results.empty():
                    self.results.get_nowait()
                if not self.thread or not self.thread.is_alive():
                    self.status = 'Starting local Whisper...'
                    self.thread = threading.Thread(target=self.listen,daemon=True)
                    self.thread.start()
            elif self.until and time.monotonic()<self.until:
                self.until = float("inf") if self.callback else time.monotonic()+100
            phrase = self.results.get_nowait() if not self.results.empty() else ''
            return {'status': self.status, 'phrase': phrase}

    def listen(self):
        try:
            import sounddevice as sd
            import numpy as np
            from faster_whisper import WhisperModel
            import psutil
            preferred = "base" if self.callback or psutil.virtual_memory().available <= 4 * 1024**3 else "small"
            model_name = os.getenv("MOCHI_WHISPER_MODEL") or preferred
            options = dict(device='cpu',compute_type='int8',cpu_threads=3,local_files_only=True)
            for name in dict.fromkeys((model_name, "base", "tiny.en")):
                try:
                    model = WhisperModel(name, **options)
                    break
                except (OSError, RuntimeError, ValueError):
                    if name == "tiny.en":
                        raise
            if time.monotonic() >= self.until:
                return
            # Keep capturing short follow-ups while the previous phrase transcribes.
            audio = queue.Queue(maxsize=200)
            def capture(data, frames, timing, status):
                if time.monotonic()<self.silent_until or audio.full():
                    return
                audio.put_nowait(data[:,0].copy())
            with sd.InputStream(samplerate=16000,channels=1,dtype='float32',blocksize=800,callback=capture):
                self.status = 'Listening locally'
                noise = .0015
                buf,quiet,active = [],0,0
                while time.monotonic() < self.until:
                    try:
                        chunk=audio.get(timeout=.2)
                    except queue.Empty:
                        if time.monotonic()<self.silent_until:
                            buf,quiet,active=[],0,0
                        continue
                    if time.monotonic()<self.silent_until:
                        buf,quiet,active = [],0,0
                        continue
                    buf.append(chunk)
                    level = float(np.sqrt(np.mean(chunk**2)))
                    if not active or level<noise:
                        noise = .95*noise+.05*min(level,.012)
                    if level > max(.003,noise*2.35):
                        active += 1
                        quiet = 0
                    else:
                        quiet += 1
                    if not active:
                        buf = buf[-4:]
                    elif quiet>=8 or len(buf)>=240:
                        if active>=3:
                            segments,_ = model.transcribe(np.concatenate(buf),language='en',
                                beam_size=1 if self.callback else 3,condition_on_previous_text=False,
                                hotwords='Mochi, undergo, ChatGPT, Chrome, Brave browser, HiAnime, Antigravity IDE, Notepad, split screen, type here, WhatsApp, Instagram, this project, last project, Discord, Northern Lights, gaming mode, study mode, wallpaper, apply, undo, cancel')
                            text = ' '.join(seg.text.strip() for seg in segments if seg.no_speech_prob<.65)
                            if text and time.monotonic()>self.silent_until and not self.results.full() and time.monotonic()<self.until:
                                callback = self.callback
                                if callback:
                                    callback(text)
                                else:
                                    self.results.put_nowait(text)
                        buf,quiet,active = [],0,0
        except Exception as exc:
            self.status = 'Microphone or model unavailable: '+str(exc)[:110]
        finally:
            self.until = 0
            if self.status in ('Starting local Whisper...', 'Listening locally'):
                self.status = 'Off'

listener = Listener()
