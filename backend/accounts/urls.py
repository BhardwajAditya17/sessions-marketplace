from django.urls import path

from . import views

urlpatterns = [
    path("auth/providers/", views.ProvidersView.as_view()),
    path("auth/refresh/", views.RefreshView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("auth/<str:provider>/url/", views.OAuthStartView.as_view()),
    path("auth/<str:provider>/callback/", views.OAuthCallbackView.as_view()),
    path("me/", views.ProfileView.as_view()),
    path("me/become-creator/", views.BecomeCreatorView.as_view()),
]
