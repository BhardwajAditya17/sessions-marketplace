from django.urls import path

from . import views

urlpatterns = [
    path("sessions/", views.SessionList.as_view()),
    path("sessions/<int:pk>/", views.SessionDetail.as_view()),
    path("sessions/<int:pk>/book/", views.BookSession.as_view()),
    path("sessions/<int:pk>/cancel/", views.SessionCancel.as_view()),
    path("bookings/", views.MyBookings.as_view()),
    path("bookings/<int:pk>/cancel/", views.CancelBooking.as_view()),
    path("bookings/<int:pk>/verify/", views.VerifyPayment.as_view()),
    path("creator/sessions/", views.CreatorSessions.as_view()),
    path("creator/bookings/", views.CreatorBookings.as_view()),
    path("creator/stats/", views.CreatorStats.as_view()),
    path("payments/razorpay/webhook/", views.RazorpayWebhook.as_view()),
]
