from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from google.auth import exceptions as google_auth_exceptions
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import id_token
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .forms import RegisterForm
from .models import Profile


def _token_response(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {
        "token": token.key,
        "is_moderator": user.is_moderator,
    }


@api_view(["POST"])
@permission_classes([AllowAny])
def api_register(request):
    payload = request.data.copy()
    payload["moderator_key"] = ""
    form = RegisterForm(payload)
    if not form.is_valid():
        return Response(
            {"errors": form.errors.get_json_data()},
            status=status.HTTP_400_BAD_REQUEST,
        )

    email = form.cleaned_data["email"].strip().lower()
    User = get_user_model()
    if User.objects.filter(email__iexact=email).exists() or Profile.objects.filter(
        email__iexact=email
    ).exists():
        return Response(
            {
                "errors": {
                    "email": [{"message": "This email address is already in use."}]
                }
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        with transaction.atomic():
            user = form.save()
            response_data = _token_response(user)
    except IntegrityError:
        return Response(
            {
                "errors": {
                    "email": [{"message": "This email address is already in use."}]
                }
            },
            status=status.HTTP_409_CONFLICT,
        )

    return Response(response_data, status=status.HTTP_201_CREATED)


def _google_username(email):
    User = get_user_model()
    base = slugify(email.partition("@")[0])[:150] or "google-user"
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix_text = str(suffix)
        candidate = f"{base[:150 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    return candidate


def _google_claim_text(claims, key, max_length):
    value = claims.get(key)
    if not isinstance(value, str):
        return ""
    return value.strip()[:max_length]


@api_view(["POST"])
@permission_classes([AllowAny])
def api_google_auth(request):
    if not settings.GOOGLE_CLIENT_ID:
        return Response(
            {"detail": "Google sign-in is not configured on the server."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    encoded_token = request.data.get("id_token")
    if not isinstance(encoded_token, str) or not encoded_token:
        return Response(
            {"detail": "An ID token is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        claims = id_token.verify_oauth2_token(
            encoded_token,
            GoogleAuthRequest(),
            audience=settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        return Response(
            {"detail": "The Google ID token is invalid or expired."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    except google_auth_exceptions.TransportError:
        return Response(
            {"detail": "Google verification is temporarily unavailable."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    email = _google_claim_text(claims, "email", 254).lower()
    if (
        not claims.get("sub")
        or not email
        or claims.get("email_verified") is not True
    ):
        return Response(
            {"detail": "Google must provide a verified email address."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    User = get_user_model()
    user = User.objects.filter(email__iexact=email).order_by("pk").first()
    if user is not None and user.is_banned:
        return Response(
            {"detail": "This account has been banned."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if user is None and Profile.objects.filter(email__iexact=email).exists():
        return Response(
            {"detail": "This email address is already linked to another account."},
            status=status.HTTP_409_CONFLICT,
        )

    created = user is None
    try:
        with transaction.atomic():
            if user is None:
                given_name = _google_claim_text(claims, "given_name", 150)
                family_name = _google_claim_text(claims, "family_name", 150)
                user = User.objects.create_user(
                    username=_google_username(email),
                    email=email,
                    password=None,
                    first_name=given_name,
                    last_name=family_name,
                )
                full_name = _google_claim_text(claims, "name", 255)
                Profile.objects.get_or_create(
                    user=user,
                    defaults={
                        "username": user.username,
                        "full_name": full_name or user.username,
                        "email": email,
                    },
                )
            response_data = _token_response(user)
    except IntegrityError:
        return Response(
            {"detail": "An account with this Google email already exists."},
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        response_data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def api_obtain_token(request):
    serializer = AuthTokenSerializer(
        data=request.data,
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    user = serializer.validated_data["user"]
    if user.is_banned:
        return Response(
            {"detail": "This account has been banned."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return Response(_token_response(user))


@api_view(["POST"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def api_logout(request):
    request.auth.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
