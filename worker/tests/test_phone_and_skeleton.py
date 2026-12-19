import json
import urllib.error
import urllib.request

import cv2
import numpy as np
import pytest

from safesight_worker import audit
from safesight_worker.phone_source import PhoneSource, ensure_cert
from safesight_worker.privacy import mask_with_skeleton, render_silhouette_png


def jpeg(color=(10, 200, 30)):
    img = np.full((120, 160, 3), color, np.uint8)
    return cv2.imencode(".jpg", img)[1].tobytes()


@pytest.fixture
def phone():
    src = PhoneSource(port=0, key="k123", tls=False, host="127.0.0.1",
                      status_fn=lambda: {"activity": "sitting", "zone": "chair", "reliable": True})
    yield src
    src.release()


def post(src, path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{src.port}{path}", data=body, method="POST")
    return urllib.request.urlopen(req, timeout=3)


def test_phone_frame_reaches_read_and_returns_status(phone):
    r = post(phone, "/frame?k=k123", jpeg())
    assert json.loads(r.read())["activity"] == "sitting"
    ok, frame = phone.read(timeout=1)
    assert ok and frame.shape == (120, 160, 3)


def test_phone_read_times_out_without_frames(phone):
    assert phone.read(timeout=0.1) == (True, None)


def test_wrong_key_is_rejected(phone):
    with pytest.raises(urllib.error.HTTPError) as e:
        post(phone, "/frame?k=wrong", jpeg())
    assert e.value.code == 403
    assert phone.read(timeout=0.1) == (True, None)


def test_garbage_and_oversized_frames_rejected(phone):
    with pytest.raises(urllib.error.HTTPError) as e:
        post(phone, "/frame?k=k123", b"not a jpeg")
    assert e.value.code == 400
    with pytest.raises(urllib.error.URLError):  # server answers 413 and hangs up, so the client may see a reset
        post(phone, "/frame?k=k123", b"x" * 2_100_000)
    assert phone.read(timeout=0.1) == (True, None)  # nothing got through


def test_page_needs_key_and_serves_camera_page(phone):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(f"http://127.0.0.1:{phone.port}/", timeout=3)
    assert e.value.code == 403
    html = urllib.request.urlopen(f"http://127.0.0.1:{phone.port}/?k=k123", timeout=3).read().decode()
    assert "getUserMedia" in html


def test_only_newest_frame_is_kept(phone):
    post(phone, "/frame?k=k123", jpeg((255, 0, 0)))
    post(phone, "/frame?k=k123", jpeg((0, 0, 255)))
    ok, frame = phone.read(timeout=1)
    assert frame[60, 80, 2] > 200  # second (red in BGR) frame


def test_certificate_is_created_and_reused(tmp_path):
    a = ensure_cert(tmp_path, "192.168.1.50")
    before = (tmp_path / "cert.pem").read_bytes()
    assert ensure_cert(tmp_path, "192.168.1.50") == a and (tmp_path / "cert.pem").read_bytes() == before
    ensure_cert(tmp_path, "192.168.1.77")  # new LAN address -> regenerated
    assert (tmp_path / "cert.pem").read_bytes() != before


def test_skeleton_stays_binary_and_visible():
    mask = np.zeros((480, 640), np.float32)
    mask[100:460, 250:390] = 1.0                      # a white "person"
    lm = np.zeros((33, 3))
    lm[:, 2] = 1.0
    for i, (x, y) in {11: (.45, .3), 12: (.55, .3), 23: (.46, .6), 24: (.54, .6), 25: (.46, .8), 26: (.54, .8),
                      27: (.46, .95), 28: (.54, .95), 13: (.43, .45), 14: (.57, .45), 15: (.43, .55), 16: (.57, .55),
                      0: (.5, .2)}.items():
        lm[i, :2] = (x, y)
    out = mask_with_skeleton(mask, lm)
    assert mask.min() == 0 and mask.max() == 1 and mask[300, 320] == 1  # input untouched
    assert out[int(.3 * 480), 320] == 0                                 # shoulder line drawn in black
    from safesight_worker.privacy import silhouette_image
    img = silhouette_image(out)
    assert set(np.unique(img)) <= {0, 255}
    png = render_silhouette_png(out)
    assert png.startswith(b"\x89PNG")


def test_skeleton_handles_missing_person():
    assert mask_with_skeleton(None, None) is None
    m = np.ones((10, 10), np.float32)
    assert mask_with_skeleton(m, None) is m


def test_audit_still_passes_with_phone_server():
    assert not [r for r in audit.static_checks() if not r[1]]
    assert not [r for r in audit.runtime_checks() if not r[1]]
