"""Fetch the optional loopback chat runtime into per-user storage."""
import hashlib
import os
from pathlib import Path
from zipfile import ZipFile
import requests

ROOT = Path(os.getenv('LOCALAPPDATA', Path.home()/'.local/share')) / 'Mochi' / 'chat'
MODEL = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
BUILD = 'b13407'


def download(url, name, digest):
    path = ROOT / name
    if path.exists():
        with path.open('rb') as cached:
            if hashlib.file_digest(cached,'sha256').hexdigest() == digest:
                return path
    temp = path.with_suffix('.part')
    with requests.get(url, stream=True, timeout=(15, 90)) as response:
        response.raise_for_status()
        with temp.open('wb') as f:
            for block in response.iter_content(1024**2):
                f.write(block)
    with temp.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != digest:
            raise ValueError('Download checksum failed for ' + name)
    temp.replace(path)
    print('Verified', name, flush=True)
    return path


if __name__ == '__main__':
    ROOT.mkdir(parents=True, exist_ok=True)
    archive = download(f'https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/llama-{BUILD}-bin-win-cpu-x64.zip',
                       BUILD+'.zip', 'b7b6f662e356df2e35a6ed129361c509f5e79b552aad1f8afe55c6d38160cba1')
    with ZipFile(archive) as z:
        z.extractall(ROOT / BUILD)
    download('https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/'+MODEL,
             MODEL, '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e')
