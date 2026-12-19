# SafeSight

**Privacy-Preserving Elderly Care Monitoring Through Computer Vision**

SafeSight is a Final Year Project focused on monitoring elderly residents, identifying unusual activities, and supporting caregivers through automated alerts. The system uses computer vision while prioritizing resident privacy.

## Key Features

- Real-time posture and activity monitoring.
- Rule-based suspected fall detection.
- Furniture detection and location estimation.
- Face recognition for resident identification.
- Privacy-preserving silhouette generation.
- Caregiver dashboard and event tracking.
- Telegram and email notifications.

## Tech Stack

| Component | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Backend | Django, Django REST Framework |
| Computer Vision | OpenCV, MediaPipe, YOLOv8 |
| Face Recognition | YuNet, SFace |
| Database | SQLite |
| Communication | WebSockets |
| Notifications | Telegram Bot, Resend |

## Architecture

```text
Camera
  → Python Monitoring Worker
  → Django REST API
  → SQLite Database
  → Next.js Dashboard
  → Caregiver Notifications
```

## Project Status

The current prototype includes computer vision-based monitoring, posture classification, suspected fall detection, resident identification, privacy silhouettes, and caregiver notifications.

Personalized routine learning and real-world evaluation remain future development tasks.

## Limitations

- Single-camera, single-resident setup.
- Detection thresholds require further validation.
- Real-world evaluation is pending.
- Further security and deployment improvements are required.

---

**SafeSight is an academic research prototype and is not a replacement for professional or clinical care.**
