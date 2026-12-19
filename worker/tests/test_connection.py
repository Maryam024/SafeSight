"""The worker and backend must agree on the API key, and say so clearly when they do not."""
import sys
import types

import numpy as np
import pytest
import requests

import client
import main as worker_main
from safesight_worker import pose as pose_module
from safesight_worker.sender import _QuietLog


# ---- finding the key ------------------------------------------------------------------------------------------------
def test_key_is_read_from_the_backend_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKER_API_KEY", raising=False)
    (tmp_path / ".env").write_text('# comment\nSESSION_DAYS=14\nWORKER_API_KEY="change-me-too"   # the shared key\n', encoding="utf-8")
    src = client._load_env((("backend/.env", tmp_path / ".env"),))
    assert client.os.environ["WORKER_API_KEY"] == "change-me-too"
    assert src["WORKER_API_KEY"] == "backend/.env"


def test_worker_env_file_beats_backend_env_and_a_real_variable_beats_both(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKER_API_KEY", raising=False)
    (tmp_path / "w.env").write_text("WORKER_API_KEY=from-worker\n")
    (tmp_path / "b.env").write_text("WORKER_API_KEY=from-backend\n")
    client._load_env((("worker/.env", tmp_path / "w.env"), ("backend/.env", tmp_path / "b.env")))
    assert client.os.environ["WORKER_API_KEY"] == "from-worker"
    monkeypatch.setenv("WORKER_API_KEY", "typed-in-terminal")
    client._load_env((("worker/.env", tmp_path / "w.env"),))
    assert client.os.environ["WORKER_API_KEY"] == "typed-in-terminal"


def test_missing_env_files_are_fine(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKER_API_KEY", raising=False)
    assert client._load_env((("x", tmp_path / "nope.env"),)) == {}


# ---- the start-up check ------------------------------------------------------------------------------------------------
class Args:
    dry_run = False


def fake_response(status):
    r = requests.Response()
    r.status_code = status
    return r


def test_rejected_key_stops_the_worker_with_instructions(monkeypatch, capsys):
    monkeypatch.setattr(requests, "get", lambda *a, **k: fake_response(200))
    monkeypatch.setattr(client, "fetch_roster", lambda: (_ for _ in ()).throw(requests.HTTPError(response=fake_response(401))))
    with pytest.raises(SystemExit) as e:
        worker_main.check_backend(Args())
    out = capsys.readouterr().out
    assert e.value.code == 2
    assert "REJECTED" in out and "WORKER_API_KEY" in out and "backend/.env" in out and "PowerShell" in out


def test_accepted_key_says_where_it_came_from(monkeypatch, capsys):
    monkeypatch.setattr(requests, "get", lambda *a, **k: fake_response(200))
    monkeypatch.setattr(client, "fetch_roster", lambda: {"patients": []})
    worker_main.check_backend(Args())
    assert "API key accepted" in capsys.readouterr().out


def test_unreachable_backend_warns_but_keeps_running(monkeypatch, capsys):
    def boom(*a, **k):
        raise requests.ConnectionError("refused")
    monkeypatch.setattr(requests, "get", boom)
    worker_main.check_backend(Args())  # must not raise: the sender keeps retrying
    assert "cannot reach" in capsys.readouterr().out


def test_dry_run_skips_the_check(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no network in dry-run")))
    a = Args(); a.dry_run = True
    worker_main.check_backend(a)


# ---- quiet logs ---------------------------------------------------------------------------------------------------------
def test_repeated_failures_print_once_with_a_hint(capsys):
    log = _QuietLog(every_s=30)
    for _ in range(200):
        log.report("silhouette", Exception("401 Client Error: Unauthorized"))
    out = capsys.readouterr().out
    assert out.count("silhouette failed") == 1
    assert "does not match" in out


# ---- MediaPipe: frame size changes (rotating or switching a phone camera) ----------------------------------------------
class FakePose:
    """Behaves like MediaPipe's segmentation smoother: it dies if two frames differ in size."""
    instances = []

    def __init__(self, **kw):
        self.shape, self.closed = None, False
        FakePose.instances.append(self)

    def process(self, rgb):
        if self.shape is not None and rgb.shape != self.shape:
            raise RuntimeError("CalculatorGraph::Run() failed: (current_mat->rows)==(previous_mat->rows)")
        self.shape = rgb.shape
        return types.SimpleNamespace(pose_landmarks=None, segmentation_mask=None)

    def close(self):
        self.closed = True


@pytest.fixture
def fake_mediapipe(monkeypatch):
    FakePose.instances.clear()
    mp = types.ModuleType("mediapipe")
    mp.solutions = types.SimpleNamespace(pose=types.SimpleNamespace(Pose=FakePose))
    monkeypatch.setitem(sys.modules, "mediapipe", mp)


def test_frame_size_change_restarts_the_model_instead_of_crashing(fake_mediapipe):
    p = pose_module.MediapipePose()
    p.process(np.zeros((480, 640, 3), np.uint8))
    p.process(np.zeros((640, 480, 3), np.uint8))   # the phone was rotated
    p.process(np.zeros((640, 480, 3), np.uint8))
    assert len(FakePose.instances) == 2 and FakePose.instances[0].closed


def test_a_model_error_is_survived(fake_mediapipe):
    p = pose_module.MediapipePose()
    p.process(np.zeros((480, 640, 3), np.uint8))
    p._pose.shape = (10, 10, 3)                      # force the smoother's error on the next frame
    assert p.process(np.zeros((480, 640, 3), np.uint8)) is None
    assert p.process(np.zeros((480, 640, 3), np.uint8)) is None  # and it keeps working afterwards
