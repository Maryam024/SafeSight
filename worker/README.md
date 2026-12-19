# Capture worker

```bash
pip install -r requirements.txt pytest
pytest                                     # logic tests, no camera needed
python calibrate_zones.py                  # draw bed/chair/floor/doorway, press s to save zones.json
python main.py --dry-run --show            # webcam, prints events locally
python main.py                             # sends events to Django (backend must be running)
python main.py --source ../data/ur_fall/fall-01-cam0.mp4 --dry-run   # recorded videos
```

Tune thresholds in `safesight_worker/activity.py` and `fall.py` against your recordings.
Whenever you change a threshold, add a recorded clip or test that justifies it.

## Behaviour detectors (`safesight_worker/behavior.py`)

| Alert | Rule (defaults in `BehaviorConfig`) |
|---|---|
| `prolonged_inactivity` | no change of activity/zone and hip moved < 0.5 torso lengths for 2 h (4 h for daytime bed). Sleeping in bed at night is exempt. |
| `night_wandering` | walking >= 2 min within 10 min between 22:00 and 06:00 |
| `pacing` | >= 5 direction reversals (each >= 1 torso length) within 90 s |
| `failed_stand_attempts` | >= 3 rises from sitting that return to sitting within 8 s without standing 2 s, in 5 min |

Demo: `python main.py --demo --show` shrinks all thresholds (inactivity 20 s, etc.); add `--night` to test night wandering at any time of day.
Unreliable pose time never counts as inactivity.

## Privacy mode (on by default)

- `safesight_worker/privacy.py` turns the segmentation mask into a 160 px wide, strictly black/white PNG. It never receives the camera frame.
- Only event JSON and these silhouettes are sent. The backend keeps just the newest silhouette in memory.
- `--show` previews the silhouette. `--raw-preview` shows raw video locally for debugging only.
- Audit: `python privacy_audit.py` (writes `docs/privacy_audit_report.md`) and `pytest tests/test_privacy.py`.
  Re-run the audit before every demo and after any change to `sender.py`, `client.py`, `privacy.py` or `main.py`.
