"""Install the optional Windows CPU voice into per-user storage."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import requests

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Mochi" / "voice"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/{}/medium/"
FILES = {
    "en_US-amy-medium.onnx":"cf9ccdec59f05adee47173f6fb4d89e8b0c5f30c178748d2572fe4efd1d2724c",
    "en_US-amy-medium.onnx.json":"27490c2197e3e7b566b051fc0b1dae21200e72b44c209731419effdbbe0789e5",
    "en_US-ryan-medium.onnx":"33b53106e049f68a51f014e4fa10bf5a04e0f7d6668692dc05228cc4554c1d71",
    "en_US-ryan-medium.onnx.json":"d29061675e660113d51f81650e922134d94cab750271f9ce2bcb05121f925a60",
}


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    import importlib.util
    if not importlib.util.find_spec("onnxruntime"):
        subprocess.run([sys.executable, "-m", "pip", "install", "onnxruntime>=1.20,<2"],check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(ROOT/"lib"),
                    "--only-binary=:all:", "--no-deps", "piper-tts==1.4.2", "pathvalidate==3.3.1"], check=True)
    for name, digest in FILES.items():
        tmp = ROOT/(name+".part")
        with requests.get(BASE.format(name.split("-")[1])+name, stream=True, timeout=90) as response:
            response.raise_for_status()
            with tmp.open("wb") as out:
                for chunk in response.iter_content(1024**2):
                    out.write(chunk)
        with tmp.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                raise ValueError("Voice checksum mismatch: "+name)
        tmp.replace(ROOT/name)
