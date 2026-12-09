"""Tamil TTS web app (no billing, no API key). Run: python server.py  -> http://<this-pc-ip>:8080"""
import asyncio, base64, hmac, json, os, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import edge_tts

HERE = os.path.dirname(os.path.abspath(__file__))
VOICES = {"female": "ta-IN-PallaviNeural", "male": "ta-IN-ValluvarNeural"}
MAX_CHARS = 500
ACCESS_CODE = os.environ.get("ACCESS_CODE", "")  # empty = no password (local use)

def _translit_word(w):
    if not any(c.isascii() and c.isalpha() for c in w):
        return w
    url = ("https://inputtools.google.com/request?itc=ta-t-i0-und&num=1&cp=0&cs=1&ie=utf-8&oe=utf-8"
           "&app=demopage&text=" + urllib.parse.quote(w))
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            j = json.loads(r.read().decode("utf-8"))
        return j[1][0][1][0] if j[0] == "SUCCESS" else w
    except Exception:
        return w

def toTamil(text):
    lines = []
    with ThreadPoolExecutor(8) as ex:
        for line in str(text).strip().split("\n"):
            lines.append(" ".join(ex.map(_translit_word, line.split())))
    return "\n".join(lines)

def synthesize(text, voice, rate):
    text = str(text).strip()
    if not text: raise ValueError("Text is empty")
    if len(text) > MAX_CHARS: raise ValueError(f"Text too long (max {MAX_CHARS} characters)")
    pct = int((float(rate) - 1) * 100)
    async def run():
        out = b""
        async for ch in edge_tts.Communicate(text, VOICES.get(voice, VOICES["female"]), rate=f"{pct:+d}%").stream():
            if ch["type"] == "audio": out += ch["data"]
        return out
    return base64.b64encode(asyncio.run(run())).decode()

API = {"toTamil": toTamil, "synthesize": synthesize}

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        with open(os.path.join(HERE, "index.html"), "rb") as f: self._send(200, f.read(), "text/html")
    def do_POST(self):
        fn = self.path.removeprefix("/api/")
        given = self.headers.get("X-Access-Code", "")
        if ACCESS_CODE and not hmac.compare_digest(given.encode(), ACCESS_CODE.encode()):
            return self._send(401, json.dumps({"error": "Access code galat hai ya khali hai"}).encode())
        try:
            args = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self._send(200, json.dumps({"result": API[fn](*args)}).encode())
        except Exception as e:
            self._send(400, json.dumps({"error": str(e)}).encode())
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"Running on http://0.0.0.0:{port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
