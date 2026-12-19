"""Week-1 task: open webcam, run MediaPipe Pose, print confidence and a crude activity guess.
Press q to quit. Nothing is saved or sent.

    python pose_probe.py
"""
import cv2
import mediapipe as mp

mp_pose = mp.solutions.pose
mp_draw = mp.solutions.drawing_utils
MIN_VISIBILITY = 0.5


def guess_activity(lm):
    """Very rough placeholder: compare torso orientation. Replace with real logic in November."""
    L = mp_pose.PoseLandmark
    sh = ((lm[L.LEFT_SHOULDER].x + lm[L.RIGHT_SHOULDER].x) / 2, (lm[L.LEFT_SHOULDER].y + lm[L.RIGHT_SHOULDER].y) / 2)
    hip = ((lm[L.LEFT_HIP].x + lm[L.RIGHT_HIP].x) / 2, (lm[L.LEFT_HIP].y + lm[L.RIGHT_HIP].y) / 2)
    dx, dy = abs(sh[0] - hip[0]), abs(sh[1] - hip[1])
    return "lying" if dx > dy else "upright"


def main():
    cap = cv2.VideoCapture(0)
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ok, frame = cap.read()
            if not ok:
                break
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            if res.pose_landmarks:
                lm = res.pose_landmarks.landmark
                conf = sum(p.visibility for p in lm) / len(lm)
                reliable = conf >= MIN_VISIBILITY
                label = f"{guess_activity(lm)} conf={conf:.2f} reliable={reliable}"
                mp_draw.draw_landmarks(frame, res.pose_landmarks, mp_pose.POSE_CONNECTIONS)
            else:
                label = "NO POSE -> Monitoring Unreliable"
            cv2.putText(frame, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow("pose probe (local only)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
