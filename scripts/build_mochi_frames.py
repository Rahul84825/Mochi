"""Bake the existing canvas animation into PNG strips for the native Qt app."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
browser = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
output = root / "assets/mochi-frames"
output.mkdir(parents=True, exist_ok=True)
messages = re.search(r"const messages=.*", (root/"app.js").read_text(encoding="utf8")).group()
with tempfile.TemporaryDirectory() as folder:
    page = Path(folder)/"render.html"
    image = base64.b64encode((root/"detective.png").read_bytes()).decode()
    cat = (root/"cat.js").read_text(encoding="utf8").replace("detective.png", "data:image/png;base64,"+image)
    (Path(folder)/"cat.js").write_text(cat, encoding="utf8")
    page.write_text("""<!doctype html><meta charset=utf-8><body><script src="cat.js"></script><script>
    """ + messages + """
    window.onerror=(m)=>document.body.textContent=m;window.onload=()=>{
      const data={};
      for(const key of [...Object.keys(messages),"gate","sleepCarry"]){
        const strip=document.createElement("canvas");
        strip.width=112*24;strip.height=100;
        const ctx=strip.getContext("2d");
        for(let i=0;i<24;i++){
          ctx.save();ctx.translate(i*112,0);ctx.beginPath();ctx.rect(0,0,112,100);ctx.clip();
          drawCat(ctx,key,i/12,i/23);ctx.restore()
        }
        data[key]=strip.toDataURL().split(",")[1];
      }
      document.body.textContent=JSON.stringify(data)
    }
    </script>""", encoding="utf8")
    html = subprocess.check_output([str(browser), "--headless", "--disable-gpu", "--no-first-run",
        "--disable-background-networking", "--user-data-dir="+folder+"/profile", "--dump-dom",
        page.as_uri()], timeout=45).decode("utf8")
    frames = json.loads(html.split("<body>")[1].split("</body>")[0])
    for key, data in frames.items():
        (output/(key+".png")).write_bytes(base64.b64decode(data))
    print(len(frames), "animations rendered")
