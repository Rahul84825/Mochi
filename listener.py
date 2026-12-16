"""Local wake listening while the companion page is open. No recording is written to disk."""
import threading
import queue
import time

class Listener:
    def __init__(self):
        self.lock = threading.Lock()
        self.results = queue.Queue(8)
        self.until = self.silent_until = 0
        self.thread = None
        self.status = 'Off'

    def poll(self, value):
        with self.lock:
            if value == 'off':
                self.until = 0
                self.status = 'Off'
                while not self.results.empty():
                    self.results.get_nowait()
            elif value == 'on':
                self.until = time.monotonic()+100
                while not self.results.empty():
                    self.results.get_nowait()
                if not self.thread or not self.thread.is_alive():
                    self.status = 'Starting local Whisper...'
                    self.thread = threading.Thread(target=self.listen,daemon=True)
                    self.thread.start()
            elif self.until and time.monotonic()<self.until:
                self.until = time.monotonic()+100
            phrase = self.results.get_nowait() if not self.results.empty() else ''
            return {'status': self.status, 'phrase': phrase}

    def listen(self):
        try:
            import sounddevice as sd
            import numpy as np
            from faster_whisper import WhisperModel
            model = WhisperModel('tiny.en', device='cpu', compute_type='int8',
                                 cpu_threads=2,local_files_only=True)
            if time.monotonic() >= self.until:
                return
            with sd.InputStream(samplerate=16000,channels=1,dtype='float32') as stream:
                self.status = 'Listening locally'
                noise = .0015
                buf,quiet,active = [],0,0
                while time.monotonic() < self.until:
                    chunk, overflow = stream.read(800)
                    if time.monotonic()<self.silent_until or overflow:
                        buf,quiet,active = [],0,0
                        continue
                    buf.append(chunk[:,0].copy())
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
                    elif quiet>=9 or len(buf)>=120:
                        if active>=3:
                            segments,_ = model.transcribe(np.concatenate(buf),language='en',
                                beam_size=1,condition_on_previous_text=False,
                                hotwords='Mochi, Hey Mochi, Jarvis, inspect, walk, wave, jump, dance, sleep, portal')
                            text = ' '.join(seg.text.strip() for seg in segments if seg.no_speech_prob<.65)
                            if text and time.monotonic()>self.silent_until and not self.results.full() and time.monotonic()<self.until:
                                self.results.put_nowait(text)
                        buf,quiet,active = [],0,0
        except Exception as exc:
            self.status = 'Microphone or model unavailable: '+str(exc)[:110]
        finally:
            self.until = 0
            if self.status in ('Starting local Whisper...', 'Listening locally'):
                self.status = 'Off'

listener = Listener()
