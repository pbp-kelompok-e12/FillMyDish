from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import BANNED_MESSAGE
from .models import SuspiciousRequest
from .permissions import IsModerator
from .serializers import ReviewSerializer, SuspiciousRequestSerializer
from .services import apply_review


class SuspiciousRequestListAPIView(ListAPIView):
    """
    GET /api/logs/            all suspicious requests, newest first
    GET /api/logs/?status=waiting|flagged|cleared   only that status
    """

    serializer_class = SuspiciousRequestSerializer
    permission_classes = [IsModerator]

    def get_queryset(self):
        queryset = SuspiciousRequest.objects.select_related("user").order_by("-id")
        wanted = self.request.query_params.get("status")
        if wanted:
            if wanted not in SuspiciousRequest.Status.values:
                raise ValidationError(
                    {"status": [f"Choose one of: {', '.join(SuspiciousRequest.Status.values)}."]}
                )
            queryset = queryset.filter(status=wanted)
        return queryset


class SuspiciousRequestReviewAPIView(APIView):
    """
    POST /api/logs/<id>/review/   body: {"status": "cleared" | "flagged"}

    Returns the updated log entry.
    """

    permission_classes = [IsModerator]

    def post(self, request, log_id):
        log = get_object_or_404(
            SuspiciousRequest.objects.select_related("user"), pk=log_id
        )
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        apply_review(log, serializer.validated_data["status"])
        return Response(SuspiciousRequestSerializer(log).data)


class BanAwareObtainAuthToken(ObtainAuthToken):
    """
    POST /api/auth/token/ exactly like DRF's obtain_auth_token, except that a
    banned account is refused (the website's login form refuses it too).
    """

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        if user.is_banned:
            return Response(
                {"non_field_errors": [BANNED_MESSAGE]},
                status=status.HTTP_403_FORBIDDEN,
            )
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "is_moderator": user.is_moderator or user.is_superuser})
