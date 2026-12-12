from django.urls import path

from . import views

urlpatterns = [
    path("auth/status/", views.AuthStatus.as_view()),
    path("auth/signup/", views.Signup.as_view()),
    path("auth/login/", views.Login.as_view()),
    path("auth/logout/", views.Logout.as_view()),
    path("auth/me/", views.Me.as_view()),
    path("auth/change-password/", views.ChangePassword.as_view()),
    path("auth/forgot/", views.Forgot.as_view()),
    path("auth/reset/", views.Reset.as_view()),
    path("auth/verify/", views.VerifyEmail.as_view()),
    path("auth/resend-verification/", views.ResendVerification.as_view()),
    path("users/", views.UserList.as_view()),
    path("users/<int:pk>/", views.UserDetail.as_view()),
    path("patients/<int:pk>/login/", views.PatientLogin.as_view()),
]
