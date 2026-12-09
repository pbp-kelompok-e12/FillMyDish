import json

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    parser_classes,
    permission_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .forms import ConnectionForm, ProfileForm
from .models import Connection, Profile


def _profile_for_user(user):
    profile, _ = Profile.objects.get_or_create(
        user=user,
        defaults={
            "username": user.username,
            "full_name": user.get_full_name(),
            "email": user.email,
        },
    )
    return profile


def _profile_data(request, profile):
    user = profile.user
    image_url = profile.profile_image.url if profile.profile_image else None
    if image_url:
        image_url = request.build_absolute_uri(image_url)

    return {
        "username": profile.username or user.username,
        "full_name": profile.full_name or user.get_full_name(),
        "email": profile.email or user.email,
        "date_of_birth": (
            profile.date_of_birth.isoformat() if profile.date_of_birth else None
        ),
        "bio": profile.bio,
        "profile_image": image_url,
        "connections": list(
            profile.connections.order_by("pk").values("platform", "url")
        ),
    }


@api_view(["GET", "PATCH"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def api_profile_page(request):
    profile = _profile_for_user(request.user)
    if request.method == "GET":
        return Response(_profile_data(request, profile))

    payload = request.data.copy()
    raw_connections = request.data.get("connections", "[]")
    payload.pop("connections", None)
    if isinstance(raw_connections, list):
        connections = raw_connections
    else:
        try:
            connections = json.loads(raw_connections)
        except (TypeError, ValueError):
            return Response(
                {"errors": {"connections": ["Must be a valid JSON list."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

    if not isinstance(connections, list):
        return Response(
            {"errors": {"connections": ["Must be a list."]}},
            status=status.HTTP_400_BAD_REQUEST,
        )

    validated_connections = []
    for index, value in enumerate(connections):
        if not isinstance(value, dict):
            return Response(
                {"errors": {"connections": [f"Connection {index + 1} must be an object."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not value.get("platform") and not value.get("url"):
            continue
        form = ConnectionForm(data=value)
        if not form.is_valid():
            return Response(
                {"errors": {"connections": form.errors.get_json_data()}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        validated_connections.append(form.cleaned_data)

    form = ProfileForm(payload, request.FILES, instance=profile)
    if not form.is_valid():
        return Response(
            {"errors": form.errors.get_json_data()},
            status=status.HTTP_400_BAD_REQUEST,
        )

    username = form.cleaned_data["username"].strip()
    User = get_user_model()
    if User.objects.filter(username__iexact=username).exclude(pk=request.user.pk).exists():
        return Response(
            {"errors": {"username": [{"message": "This username is already in use."}]}},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        with transaction.atomic():
            profile = form.save()
            request.user.username = username
            request.user.email = form.cleaned_data["email"].strip()
            request.user.save(update_fields=["username", "email"])
            profile.connections.all().delete()
            Connection.objects.bulk_create(
                [
                    Connection(profile=profile, **connection)
                    for connection in validated_connections
                ]
            )
    except IntegrityError:
        return Response(
            {"detail": "The profile conflicts with an existing account."},
            status=status.HTTP_409_CONFLICT,
        )

    return Response(_profile_data(request, profile))
