import cv2
import numpy as np

from safesight_worker import audit
from safesight_worker.faces import UNKNOWN
from safesight_worker.rgbview import MAX_W, RgbGate, render_rgb
from safesight_worker.roster import RosterSync
from safesight_worker.synthetic import skeleton


def roster(patients):
    return lambda: {"patients": patients}


def make(tmp_path, patients, photos=None):
    photos = photos or {}
    return RosterSync(tmp_path, fetch_roster=roster(patients), fetch_photo=lambda pid: photos.get(pid, b"\xff\xd8\xff" + bytes([pid])),
                      report=lambda c: None)


def test_sync_downloads_new_photos_and_keeps_manual_ones(tmp_path):
    manual = tmp_path / "Ahmed"
    manual.mkdir()
    (manual / "mine.jpg").write_bytes(b"x")
    r = make(tmp_path, [{"id": 1, "name": "Ahmed", "photos": [{"id": 5, "ext": "jpg"}, {"id": 6, "ext": "png"}]}])
    assert r.sync() is True
    assert sorted(p.name for p in manual.iterdir()) == ["bk_5.jpg", "bk_6.png", "mine.jpg"]
    assert r.sync() is False  # nothing new


def test_sync_removes_photos_deleted_on_the_dashboard_but_not_manual_ones(tmp_path):
    r = make(tmp_path, [{"id": 1, "name": "Ahmed", "photos": [{"id": 5, "ext": "jpg"}]}])
    r.sync()
    (tmp_path / "Ahmed" / "mine.jpg").write_bytes(b"x")
    r2 = make(tmp_path, [{"id": 1, "name": "Ahmed", "photos": []}])
    assert r2.sync() is True
    assert [p.name for p in (tmp_path / "Ahmed").iterdir()] == ["mine.jpg"]


def test_archived_patient_folder_is_cleaned_up(tmp_path):
    make(tmp_path, [{"id": 1, "name": "Bilal", "photos": [{"id": 9, "ext": "jpg"}]}]).sync()
    assert (tmp_path / "Bilal").exists()
    assert make(tmp_path, []).sync() is True
    assert not (tmp_path / "Bilal").exists()


def test_hostile_names_never_escape_the_known_faces_folder(tmp_path):
    r = make(tmp_path / "known", [{"id": 1, "name": "../evil", "photos": [{"id": 1, "ext": "jpg"}]},
                                  {"id": 2, "name": "a/b", "photos": [{"id": 2, "ext": "jpg"}]},
                                  {"id": 3, "name": "Sara", "photos": [{"id": 3, "ext": "exe"}]}])
    r.sync()
    assert not (tmp_path / "evil").exists()
    assert [p.name for p in (tmp_path / "known").iterdir()] == ["Sara"]
    assert list((tmp_path / "known" / "Sara").iterdir()) == []  # unknown extension ignored


def test_report_counts_every_registered_name(tmp_path):
    got = {}
    r = RosterSync(tmp_path, fetch_roster=roster([{"id": 1, "name": "Ahmed", "photos": []}, {"id": 2, "name": "Bilal", "photos": []}]),
                   fetch_photo=lambda i: b"", report=lambda c: got.update(c))
    r.sync()
    r.report({"Ahmed": [1, 2, 3]})
    import time
    time.sleep(0.2)
    assert got == {"Ahmed": 3, "Bilal": 0}


# ---- RGB gate -----------------------------------------------------------------------------------------------------
FRAME = np.full((480, 640, 3), 90, np.uint8)


def gate(allow, active):
    g = RgbGate(allow=allow, state_fn=lambda: {"rgb_active": active}, send_fn=lambda b: None)
    g.refresh()
    return g


def test_gate_is_closed_unless_both_keys_are_turned():
    assert not gate(False, True).publish(FRAME, None, 1.0)
    assert not gate(True, False).publish(FRAME, None, 1.0)
    assert gate(True, True).publish(FRAME, None, 1.0)


def test_gate_closes_when_backend_unreachable():
    def boom():
        raise ConnectionError
    g = RgbGate(allow=True, state_fn=boom, send_fn=lambda b: None)
    g._server_active = True
    g.refresh()
    assert not g.active


def test_gate_rate_limit_and_newest_wins():
    g = gate(True, True)
    assert g.publish(FRAME, None, 0.0)
    assert not g.publish(FRAME, None, 0.05)   # too soon
    assert g.publish(FRAME, None, 0.3)
    assert g._q.qsize() == 1                  # only the newest picture is waiting


def test_render_rgb_is_small_jpeg_with_skeleton():
    plain = render_rgb(FRAME, None)
    lm = skeleton("standing", cx=0.5)
    marked = render_rgb(FRAME, lm)
    img = cv2.imdecode(np.frombuffer(marked, np.uint8), cv2.IMREAD_COLOR)
    assert marked.startswith(b"\xff\xd8\xff") and img.shape[1] <= MAX_W and img.ndim == 3
    assert plain != marked  # the skeleton was drawn


def test_audit_includes_rgb_checks_and_passes():
    failed = [r for r in audit.rgb_checks() if not r[1]]
    assert not failed, failed
    assert len(audit.rgb_checks()) == 3
