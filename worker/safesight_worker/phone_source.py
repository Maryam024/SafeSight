"""Phone camera as a video source.

The phone opens a web page served by THIS process (https://<laptop-ip>:8443/?k=<key>), asks for camera
permission and posts small JPEG frames to /frame. Frames are decoded in memory, handed to the pose pipeline
and dropped: only the newest one is kept, nothing is written to disk and nothing is forwarded to the backend.
That keeps the privacy rule intact: the phone and this worker are the "capture device".

Browsers only allow camera access on https (or localhost), so the server uses a self-signed certificate.
The phone shows a one-time "not private" warning: choose Advanced -> Continue.
"""
import datetime
import ipaddress
import secrets
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

MAX_FRAME_BYTES = 2_000_000

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>SafeSight phone camera</title>
<style>
 body{margin:0;font-family:system-ui,sans-serif;background:#111;color:#eee;display:flex;flex-direction:column;align-items:center;gap:12px;padding:16px}
 video{width:100%;max-width:480px;border-radius:12px;background:#000}
 button{font-size:18px;padding:12px 20px;border-radius:10px;border:0;background:#2b7de9;color:#fff}
 button.alt{background:#444}
 #st{font-size:16px;text-align:center;min-height:3em}
 .dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;background:#888}
 .ok .dot{background:#2ecc71}.bad .dot{background:#e67e22}
 small{color:#aaa;text-align:center;max-width:480px}
</style></head><body>
<h2 style="margin:0">SafeSight camera</h2>
<video id="v" playsinline muted autoplay></video>
<div id="st">Press Start, then place the phone so the room is in view.</div>
<div><button id="go">Start</button> <button id="flip" class="alt">Switch camera</button></div>
<small>Only this laptop receives the picture, over your own Wi-Fi. The dashboard shows a privacy silhouette, never this video.</small>
<canvas id="c" hidden></canvas>
<script>
const key = new URLSearchParams(location.search).get('k') || '';
const v = document.getElementById('v'), c = document.getElementById('c'), st = document.getElementById('st');
let facing = 'environment', stream = null, running = false, wake = null, sent = 0, t0 = 0;
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
function say(ok, text){ st.className = ok ? 'ok' : 'bad'; st.innerHTML = '<span class="dot"></span>' + text; }
async function open(){
  if (stream) stream.getTracks().forEach(t => t.stop());
  stream = await navigator.mediaDevices.getUserMedia({video:{facingMode:facing, width:{ideal:640}, height:{ideal:480}}, audio:false});
  v.srcObject = stream; await v.play();
}
async function start(){
  try { await open(); } catch(e){ say(false, 'Camera blocked: ' + e.message + ' (the page must be opened over https)'); return; }
  try { wake = await navigator.wakeLock.request('screen'); } catch(e){}
  if (!running){ running = true; sent = 0; t0 = performance.now(); loop(); }
}
async function loop(){
  const ctx = c.getContext('2d');
  while (running){
    const began = performance.now();
    const w = Math.min(v.videoWidth || 640, 640), h = Math.round(w * (v.videoHeight || 480) / (v.videoWidth || 640));
    c.width = w; c.height = h; ctx.drawImage(v, 0, 0, w, h);
    const blob = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.6));
    try {
      const r = await fetch('/frame?k=' + encodeURIComponent(key), {method:'POST', body: blob});
      if (r.status === 403){ say(false, 'Wrong key. Scan the QR code / open the link printed by the worker.'); running = false; return; }
      const j = await r.json(); sent++;
      const fps = (sent / ((performance.now() - t0) / 1000)).toFixed(1);
      say(j.reliable !== false, j.reliable === false ? 'Streaming (' + fps + ' fps). Person not clearly visible.' :
          'Streaming (' + fps + ' fps). Detected: <b>' + j.activity + '</b> ' + ({bed:'in bed',sofa:'on the sofa',chair:'on a chair',floor:'on the floor'}[j.zone]||''));
    } catch(e){ say(false, 'Cannot reach the laptop. Same Wi-Fi? Worker still running?'); await sleep(1500); }
    await sleep(Math.max(0, 110 - (performance.now() - began)));
  }
}
document.getElementById('go').onclick = start;
document.getElementById('flip').onclick = async () => { facing = facing === 'environment' ? 'user' : 'environment'; if (running) await open(); };
document.addEventListener('visibilitychange', async () => {
  if (document.visibilityState === 'visible' && running){ try { wake = await navigator.wakeLock.request('screen'); } catch(e){} }
});
</script></body></html>
"""


def lan_ip() -> str:
    """Best-effort LAN address of this machine (no traffic is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def ensure_cert(cert_dir, ip: str):
    """Create (once) a self-signed certificate valid for localhost and the given LAN ip."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    cert_dir = Path(cert_dir)
    cert_dir.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = cert_dir / "cert.pem", cert_dir / "key.pem"
    if cert_path.exists() and key_path.exists():
        existing = x509.load_pem_x509_certificate(cert_path.read_bytes())
        try:
            san = existing.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            if ipaddress.ip_address(ip) in san.get_values_for_type(x509.IPAddress) and \
                    existing.not_valid_after_utc > datetime.datetime.now(datetime.timezone.utc):
                return str(cert_path), str(key_path)
        except x509.ExtensionNotFound:
            pass  # regenerate
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "safesight-worker")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"),
                                                        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                                                        x509.IPAddress(ipaddress.ip_address(ip))]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                           serialization.NoEncryption()))
    return str(cert_path), str(key_path)


class PhoneSource:
    """Looks like cv2.VideoCapture to main.py: isOpened(), read(), release()."""

    def __init__(self, port=8443, key=None, status_fn=None, tls=True, cert_dir="certs", host="0.0.0.0", ip=None):
        self.key = key or secrets.token_urlsafe(6)
        self.status_fn = status_fn or (lambda: {})
        self.ip = ip or lan_ip()  # --ip overrides when a VPN/virtual adapter fools auto-detection
        self._cond = threading.Condition()
        self._frame, self._seq, self._read_seq = None, 0, 0
        self._opened = True
        self.last_frame_at = 0.0
        source = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep the console quiet: one line per frame is too noisy
                pass

            def _key_ok(self):
                return parse_qs(urlparse(self.path).query).get("k", [""])[0] == source.key

            def _reply(self, code, body: bytes, ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if urlparse(self.path).path == "/ping":  # connectivity test: open https://<ip>:8443/ping on the phone
                    return self._reply(200, b"SafeSight worker reachable", "text/plain")
                if urlparse(self.path).path != "/":
                    return self._reply(404, b"{}")
                if not self._key_ok():
                    return self._reply(403, b"Open the link printed by the worker (it contains the key).", "text/plain")
                self._reply(200, PAGE.encode(), "text/html; charset=utf-8")

            def do_POST(self):
                import json
                if urlparse(self.path).path != "/frame" or not self._key_ok():
                    return self._reply(403, b"{}")
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > MAX_FRAME_BYTES:
                    return self._reply(413, b"{}")
                frame = cv2.imdecode(np.frombuffer(self.rfile.read(n), np.uint8), cv2.IMREAD_COLOR)
                if frame is None:
                    return self._reply(400, b"{}")
                source._put(frame)
                self._reply(200, json.dumps(source.status_fn()).encode())

        self._server = ThreadingHTTPServer((host, port), Handler)
        self.port = self._server.server_address[1]
        self.scheme = "http"
        if tls:
            cert, keyfile = ensure_cert(cert_dir, self.ip)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, keyfile)
            self._server.socket = ctx.wrap_socket(self._server.socket, server_side=True)
            self.scheme = "https"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"{self.scheme}://{self.ip}:{self.port}/?k={self.key}"

    def _put(self, frame):
        with self._cond:  # only the newest frame is kept
            self._frame, self._seq = frame, self._seq + 1
            self.last_frame_at = time.monotonic()
            self._cond.notify_all()

    def isOpened(self):
        return self._opened

    def read(self, timeout=1.0):
        """Returns (True, frame) for a new frame, or (True, None) if none arrived within `timeout` seconds."""
        with self._cond:
            if not self._cond.wait_for(lambda: self._seq != self._read_seq or not self._opened, timeout):
                return True, None
            self._read_seq = self._seq
            return self._opened, self._frame

    def get(self, prop):  # mimic cv2.VideoCapture.get (fps unknown for a live stream)
        return 0

    def release(self):
        self._opened = False
        with self._cond:
            self._cond.notify_all()
        self._server.shutdown()
        self._server.server_close()
