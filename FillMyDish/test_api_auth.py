from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import Profile


class ApiAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_creates_user_profile_and_token(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "new_user",
                "email": "new@example.com",
                "full_name": "New User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="new_user")
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertFalse(user.is_moderator)
        self.assertEqual(user.profile.full_name, "New User")
        self.assertEqual(user.profile.email, "new@example.com")
        self.assertEqual(response.data["token"], Token.objects.get(user=user).key)

    @override_settings(MODERATOR_KEY="moderator-secret")
    def test_mobile_registration_cannot_set_moderator_key(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "regular_user",
                "email": "regular@example.com",
                "full_name": "Regular User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
                "moderator_key": "moderator-secret",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="regular_user")
        self.assertFalse(user.is_moderator)

    @override_settings(MODERATOR_KEY="")
    def test_empty_moderator_key_does_not_grant_moderator(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "regular_user",
                "email": "regular@example.com",
                "full_name": "Regular User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="regular_user")
        self.assertFalse(user.is_moderator)

    def test_register_rejects_mismatched_passwords(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "new_user",
                "email": "new@example.com",
                "full_name": "New User",
                "password1": "StrongPass123!",
                "password2": "DifferentPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password2", response.data["errors"])
        self.assertFalse(get_user_model().objects.filter(username="new_user").exists())

    def test_register_rejects_duplicate_email(self):
        user = get_user_model().objects.create_user(
            username="existing_user",
            email="existing@example.com",
            password="StrongPass123!",
        )
        Profile.objects.create(user=user, email="existing@example.com")

        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "new_user",
                "email": "EXISTING@example.com",
                "full_name": "New User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data["errors"])
        self.assertFalse(get_user_model().objects.filter(username="new_user").exists())

    def test_token_login_returns_moderator_status(self):
        user = get_user_model().objects.create_user(
            username="login_user",
            password="StrongPass123!",
            is_moderator=True,
        )

        response = self.client.post(
            "/api/auth/token/",
            {"username": "login_user", "password": "StrongPass123!"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_moderator"])
        self.assertEqual(response.data["token"], Token.objects.get(user=user).key)

    @override_settings(GOOGLE_CLIENT_ID="google-client-id")
    @patch("FillMyDish.api_auth.id_token.verify_oauth2_token")
    def test_google_auth_creates_user_and_token(self, verify_token):
        verify_token.return_value = {
            "sub": "google-user-id",
            "email": "google@example.com",
            "email_verified": True,
            "given_name": "Google",
            "family_name": "User",
            "name": "Google User",
        }

        response = self.client.post(
            "/api/auth/google/",
            {"id_token": "valid-id-token"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(email="google@example.com")
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.profile.full_name, "Google User")
        self.assertEqual(response.data["token"], Token.objects.get(user=user).key)

    @override_settings(GOOGLE_CLIENT_ID="google-client-id")
    @patch("FillMyDish.api_auth.id_token.verify_oauth2_token")
    def test_google_auth_rejects_unverified_email(self, verify_token):
        verify_token.return_value = {
            "sub": "google-user-id",
            "email": "google@example.com",
            "email_verified": False,
        }

        response = self.client.post(
            "/api/auth/google/",
            {"id_token": "valid-id-token"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertFalse(
            get_user_model().objects.filter(email="google@example.com").exists()
        )
