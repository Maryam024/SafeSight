import numpy as np

from safesight_worker import audit
from safesight_worker.privacy import OUT_W, SilhouetteStreamer, silhouette_image


def test_silhouette_is_binary_and_low_res():
    mask = np.random.default_rng(0).random((480, 640)).astype(np.float32)
    img = silhouette_image(mask)
    assert img.ndim == 2 and img.shape[1] == OUT_W
    assert set(np.unique(img)) <= {0, 255}


def test_blank_silhouette_when_no_person():
    assert silhouette_image(None).max() == 0


def test_streamer_rate_limit():
    s = SilhouetteStreamer(fps=5)
    due = [s.due(i / 30) for i in range(30)]
    assert 4 <= sum(due) <= 6


def test_static_audit_passes():
    failed = [r for r in audit.static_checks() if not r[1]]
    assert not failed, failed


def test_runtime_audit_passes():
    failed = [r for r in audit.runtime_checks() if not r[1]]
    assert not failed, failed


def test_audit_catches_a_colour_leak(monkeypatch):
    """The audit must FAIL if something non-silhouette is sent."""
    import cv2
    from safesight_worker import privacy

    def leaky(mask):
        colour = np.random.default_rng(1).integers(0, 256, (120, 160, 3), dtype=np.uint8)
        return cv2.imencode(".png", colour)[1].tobytes()

    monkeypatch.setattr(privacy, "render_silhouette_png", leaky)
    results = audit.runtime_checks()
    assert any(not ok for _, ok, _ in results)
