"""MediaPipe Pose wrapper. Swap this class for a YOLO-pose one to compare (same output format)."""
import cv2
import numpy as np


class MediapipePose:
    def __init__(self, complexity=1):
        self.complexity = complexity
        self.mask = None  # segmentation mask of the last processed frame (float HxW) or None
        self._shape = None
        self._pose = None
        self._build()

    def _build(self):
        import mediapipe as mp
        if self._pose is not None:
            try:
                self._pose.close()
            except Exception:
                pass
        self._pose = mp.solutions.pose.Pose(model_complexity=self.complexity, enable_segmentation=True, smooth_segmentation=True,
                                            min_detection_confidence=0.5, min_tracking_confidence=0.5)

    def process(self, bgr):
        """Returns (33, 3) array of x, y, visibility or None. The frame itself is never stored."""
        shape = bgr.shape[:2]
        if shape != self._shape:
            # MediaPipe's segmentation smoother needs every frame to be the same size. A phone changes size when it is
            # rotated or the camera is switched, so start a fresh graph instead of crashing.
            if self._shape is not None:
                print(f"[pose] picture size changed {self._shape[::-1]} -> {shape[::-1]}, restarting the pose model")
                self._build()
            self._shape = shape
        try:
            res = self._pose.process(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        except RuntimeError as exc:  # a broken graph must never stop monitoring
            print(f"[pose] model error, restarting it: {str(exc).splitlines()[0][:120]}")
            self._build()
            self.mask = None
            return None
        if not res.pose_landmarks:
            self.mask = None
            return None
        self.mask = res.segmentation_mask
        return np.array([[p.x, p.y, p.visibility] for p in res.pose_landmarks.landmark])
