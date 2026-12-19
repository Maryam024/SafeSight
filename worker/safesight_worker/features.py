"""Geometry features from 33 MediaPipe-style landmarks (x, y, visibility), y pointing down."""
from dataclasses import dataclass
from math import atan2, degrees
from typing import Optional

import numpy as np

NOSE, L_SH, R_SH, L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANK, R_ANK = 0, 11, 12, 23, 24, 25, 26, 27, 28
KEY_JOINTS = [L_SH, R_SH, L_HIP, R_HIP, L_KNEE, R_KNEE]
TORSO_JOINTS = [L_SH, R_SH, L_HIP, R_HIP]
LEG_JOINTS = [L_KNEE, R_KNEE]
ANKLE_MIN_VIS = 0.5


@dataclass
class Features:
    torso_angle: float   # degrees from vertical: 0 = upright, 90 = horizontal
    torso_len: float     # shoulder-mid to hip-mid distance (aspect corrected)
    thigh_ratio: float   # vertical hip-to-knee distance / torso length: high when standing, low when sitting
    hip_x: float         # aspect corrected, for speed calculations
    hip_x_n: float       # normalized [0,1], for zone lookup
    hip_y: float         # normalized [0,1]
    bbox_w: float
    bbox_h: float
    visibility: float    # mean visibility of key joints
    leg_ratio: Optional[float] = None  # vertical hip-to-ankle distance / torso length (None if ankles not visible)
    center_x_n: float = 0.5            # body centre (shoulders, hips, knees), normalized [0,1]
    center_y_n: float = 0.5
    vis_torso: float = 1.0
    vis_legs: float = 1.0


def unreliable_reason(lm) -> str:
    """Why can't we classify? Gives the dashboard something useful to tell the person."""
    if lm is None:
        return "no_person"
    pts = np.asarray(lm, dtype=float)
    if pts.shape[0] < 29:
        return "no_person"
    vis = pts[:, 2]
    if vis[TORSO_JOINTS].mean() < 0.5:
        return "torso_hidden"
    if vis[LEG_JOINTS].mean() < 0.5:
        return "legs_hidden"
    return "low_confidence"


def extract(lm, aspect: float = 1.0) -> Optional[Features]:
    if lm is None:
        return None
    pts = np.asarray(lm, dtype=float)
    if pts.shape[0] < 29:
        return None
    xy = pts[:, :2].copy()
    xy[:, 0] *= aspect
    vis = pts[:, 2]

    sh = (xy[L_SH] + xy[R_SH]) / 2
    hip = (xy[L_HIP] + xy[R_HIP]) / 2
    knee = (xy[L_KNEE] + xy[R_KNEE]) / 2
    v = sh - hip
    torso_len = float(np.hypot(v[0], v[1]))
    if torso_len < 1e-3:
        return None

    leg_ratio = None
    ank_ok = vis[[L_ANK, R_ANK]] >= ANKLE_MIN_VIS
    if ank_ok.all():
        ankle = (xy[L_ANK] + xy[R_ANK]) / 2
        leg_ratio = float((ankle[1] - hip[1]) / torso_len)

    mask = vis > 0.3
    sel = xy[mask] if mask.sum() >= 5 else xy
    centre = np.mean(pts[[L_SH, R_SH, L_HIP, R_HIP, L_KNEE, R_KNEE], :2], axis=0)
    return Features(
        torso_angle=degrees(atan2(abs(v[0]), abs(v[1]) + 1e-9)),
        torso_len=torso_len,
        thigh_ratio=float(abs(knee[1] - hip[1]) / torso_len),
        hip_x=float(hip[0]),
        hip_x_n=float(hip[0] / aspect),
        hip_y=float(hip[1]),
        bbox_w=float(sel[:, 0].max() - sel[:, 0].min()),
        bbox_h=float(sel[:, 1].max() - sel[:, 1].min()),
        visibility=float(vis[KEY_JOINTS].mean()),
        leg_ratio=leg_ratio,
        center_x_n=float(centre[0]),
        center_y_n=float(centre[1]),
        vis_torso=float(vis[TORSO_JOINTS].mean()),
        vis_legs=float(vis[LEG_JOINTS].mean()),
    )
