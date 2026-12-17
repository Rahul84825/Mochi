"""Optional text-only inference for the companion. Never dispatch model output."""
import atexit
import json
import re
import secrets
import socket
import subprocess
import threading
import time
from collections import deque

import requests
from scripts.setup_mochi_chat import BUILD, MODEL, ROOT

SYSTEM = """You are Mochi, a friendly detective cat on the user's desktop. Reply to what they mean in natural conversational English. The user speaks Indian English, sometimes mixing in Hindi. Allow for missing words and speech recognition mistakes. Do not correct their grammar unless asked. Use recent context. Respect the user's exact time and quantity constraints. Never substitute a different duration. If unsure ask one short clarifying question. You cannot operate apps or see the screen. Never say you completed a task. No roleplay directions, markdown, emoji, or introductions. Give one helpful, specific answer in at most two short sentences, under 40 words."""


class LocalChat:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()
        self.history = deque(maxlen=6)
        self.last = 0
        self.cleanup = None
        self.http = requests.Session()
        self.http.trust_env = False
        atexit.register(self.close)

    def _start(self):
        if self.process and self.process.poll() is None:
            return
        executable = ROOT / BUILD / 'llama-server.exe'
        if not executable.is_file() or not (ROOT / MODEL).is_file():
            raise FileNotFoundError('Run python scripts/setup_mochi_chat.py')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port = str(sock.getsockname()[1])
        self.url = 'http://127.0.0.1:'+port
        key = secrets.token_urlsafe(32)
        self.http.headers['Authorization'] = 'Bearer '+key
        self.process = subprocess.Popen(
            [str(executable), '-m',str(ROOT / MODEL),'--host','127.0.0.1','--port',port,
             '--threads','4','--parallel','1','-c','2048','--no-webui','--log-disable',
             '--api-key',key,'--no-warmup'],
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        deadline = time.monotonic()+14
        while time.monotonic()<deadline and self.process.poll() is None:
            try:
                if self.http.get(self.url+'/health',timeout=.35).ok:
                    return
            except requests.RequestException:
                pass
            time.sleep(.1)
        self._stop()
        raise RuntimeError('Local model did not start')

    def _stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                # TimeoutExpired embeds the full command (including the local API key).
                self.process.kill()
                self.process.wait()
        self.process = None

    def close(self):
        with self.lock:
            if self.cleanup:
                self.cleanup.cancel()
            self._stop()
            self.history.clear()

    def remember(self, question, reply):
        # Local rules should never have to wait for model generation.
        if not self.lock.acquire(blocking=False):
            return
        try:
            if time.monotonic()-self.last>180:
                self.history.clear()
            self.history.extend(({'role':'user','content':question},
                                 {'role':'assistant','content':reply}))
            self.last=time.monotonic()
        finally:
            self.lock.release()

    @staticmethod
    def sentences(response):
        text = ''
        for line in response.iter_lines(chunk_size=1,decode_unicode=False):
            if not line.startswith(b'data:'):
                continue
            event=line[5:].strip()
            if event==b'[DONE]':
                break
            choice=json.loads(event)['choices'][0]
            text+=choice['delta'].get('content') or ''
            # Stop decoding after two complete sentences, not decimal points.
            ends=list(re.finditer(r'[.!?]+(?=\s|$)',text))
            if len(ends)>=2 or choice.get('finish_reason')=='length':
                if ends:
                    text=text[:ends[min(1,len(ends)-1)].end()]
                break
        return ' '.join(text.split())

    def answer(self, question):
        if not self.lock.acquire(blocking=False):
            return None
        try:
            if self.cleanup:
                self.cleanup.cancel()
            self._start()
            if time.monotonic()-self.last>180:
                self.history.clear()
            user = {'role':'user','content':question}
            with self.http.post(self.url+'/v1/chat/completions',json={
                'model':'mochi','messages':[{'role':'system','content':SYSTEM},*self.history,user],
                'max_tokens':76,'temperature':.55,'repeat_penalty':1.1,
                'stream':True},stream=True,timeout=16,allow_redirects=False) as result:
                result.raise_for_status()
                answer=self.sentences(result)
            if not answer:
                return None
            self.history.extend((user,{'role':'assistant','content':answer}))
            self.last=time.monotonic()
            return answer[:480]
        except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, requests.RequestException):
            self._stop()
            return None
        finally:
            if self.process:
                self.cleanup=threading.Timer(180,self.close)
                self.cleanup.daemon=True
                self.cleanup.start()
            self.lock.release()
