from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views, views_people, views_video

router = DefaultRouter()
router.register("patients", views_people.PatientViewSet, basename="patient")
router.register("caregivers", views_people.CaregiverViewSet, basename="caregiver")

urlpatterns = [
    path("events/", views.EventListCreate.as_view()),
    path("silhouette/", views.SilhouetteView.as_view()),
    path("status/", views.StatusView.as_view()),
    path("alerts/", views.AlertList.as_view()),
    path("health/", views.HealthView.as_view()),
    path("history/", views.HistoryView.as_view()),
    path("sos/", views.SOSView.as_view()),
    path("alerts/<int:pk>/ack-link/", views.ack_link),
    path("alerts/<int:pk>/acknowledge/", views.AlertAcknowledge.as_view()),
    # patients, caregivers, faces
    path("patients/<int:pk>/photos/", views_people.PatientPhotos.as_view()),
    path("patients/<int:pk>/photos/<int:photo_id>/", views_people.PatientPhotoDetail.as_view()),
    path("worker/roster/", views_people.WorkerRoster.as_view()),
    path("worker/photos/<int:photo_id>/", views_people.WorkerPhoto.as_view()),
    path("worker/face-status/", views_people.WorkerFaceStatus.as_view()),
    path("audit/", views_people.AuditList.as_view()),
    path("system/", views_people.SystemInfo.as_view()),
    # real-picture verification view
    path("video/state/", views_video.VideoState.as_view()),
    path("video/request/", views_video.VideoRequest.as_view()),
    path("video/stop/", views_video.VideoStop.as_view()),
    path("video/latest/", views_video.VideoFrame.as_view()),
    path("video/", views_video.VideoFrame.as_view()),
    path("", include(router.urls)),
]
