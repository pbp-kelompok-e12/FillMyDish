from django.urls import path

from moderation.views import *
from moderation.api_views import (
    SuspiciousRequestListAPIView,
    SuspiciousRequestReviewAPIView,
)
app_name = "moderation"

urlpatterns = [
    path("logs/", show_logs, name="show_logs"),
    path("logs/list", logs_list, name="logs_list"),
    path("logs/<int:log_id>/review/", review, name="review"),
    path("api/logs/", SuspiciousRequestListAPIView.as_view(), name="api_logs"),
    path(
        "api/logs/<int:log_id>/review/",
        SuspiciousRequestReviewAPIView.as_view(),
        name="api_log_review",
    ),
]