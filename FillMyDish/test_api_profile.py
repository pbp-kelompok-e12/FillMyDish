from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import Connection, Profile


class ApiProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="profile_user",
            email="profile@example.com",
            password="StrongPass123!",
        )
        self.profile = Profile.objects.create(
            user=self.user,
            username="profile_user",
            full_name="Profile User",
            email="profile@example.com",
            bio="A real profile bio",
        )
        self.client = APIClient()
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_get_returns_only_authenticated_users_saved_profile(self):
        Connection.objects.create(
            profile=self.profile,
            platform="GitHub",
            url="https://github.com/profile-user",
        )

        response = self.client.get("/api/profile-page/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], "profile_user")
        self.assertEqual(response.data["full_name"], "Profile User")
        self.assertEqual(response.data["bio"], "A real profile bio")
        self.assertEqual(
            response.data["connections"],
            [{"platform": "GitHub", "url": "https://github.com/profile-user"}],
        )

    def test_get_requires_authentication(self):
        self.client.credentials()

        response = self.client.get("/api/profile-page/")

        self.assertEqual(response.status_code, 401)

    def test_patch_updates_profile_and_connections(self):
        response = self.client.patch(
            "/api/profile-page/",
            {
                "username": "updated_user",
                "full_name": "Updated User",
                "email": "updated@example.com",
                "date_of_birth": "2004-02-03",
                "bio": "Updated bio",
                "connections": [
                    {
                        "platform": "Website",
                        "url": "https://example.com",
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.user.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertEqual(self.user.username, "updated_user")
        self.assertEqual(self.user.email, "updated@example.com")
        self.assertEqual(self.profile.full_name, "Updated User")
        self.assertEqual(self.profile.bio, "Updated bio")
        self.assertEqual(self.profile.connections.count(), 1)
        self.assertEqual(response.data["connections"][0]["platform"], "Website")

    def test_patch_rejects_invalid_connection_without_saving_profile(self):
        response = self.client.patch(
            "/api/profile-page/",
            {
                "username": "updated_user",
                "full_name": "Updated User",
                "email": "updated@example.com",
                "date_of_birth": "",
                "bio": "Updated bio",
                "connections": [
                    {
                        "platform": "Website",
                        "url": "not-a-url",
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.username, "profile_user")
        self.assertEqual(self.profile.bio, "A real profile bio")
