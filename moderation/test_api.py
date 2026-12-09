from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from FillMyDish.models import User
from moderation.models import SuspiciousRequest


class ModerationAPITestCase(APITestCase):
    def setUp(self):
        self.moderator = User.objects.create_user(
            username="testmod", password="pass12345", is_moderator=True
        )
        self.user = User.objects.create_user(username="testuser", password="pass12345")
        self.log = SuspiciousRequest.objects.create(
            user=self.user, arguments=["affghjkghj"]
        )
        self.mod_token = Token.objects.create(user=self.moderator)
        self.user_token = Token.objects.create(user=self.user)

    def as_user(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def review(self, log, status, token=None):
        self.as_user(token or self.mod_token)
        return self.client.post(
            reverse("moderation:api_log_review", args=[log.pk]),
            {"status": status},
            format="json",
        )


class LogListTests(ModerationAPITestCase):
    url = "moderation:api_logs"

    def test_anonymous_gets_401(self):
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 401)

    def test_regular_user_gets_403(self):
        self.as_user(self.user_token)
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 403)

    def test_moderator_sees_the_same_fields_as_the_web_cards(self):
        self.as_user(self.mod_token)
        response = self.client.get(reverse(self.url))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [
                {
                    "id": self.log.pk,
                    "username": "testuser",
                    "arguments": ["affghjkghj"],
                    "status": "waiting",
                    "status_display": "Waiting",
                }
            ],
        )

    def test_empty_list(self):
        SuspiciousRequest.objects.all().delete()
        self.as_user(self.mod_token)
        self.assertEqual(self.client.get(reverse(self.url)).json(), [])

    def test_newest_first(self):
        newer = SuspiciousRequest.objects.create(user=self.user, arguments=["zzzz"])
        self.as_user(self.mod_token)
        ids = [row["id"] for row in self.client.get(reverse(self.url)).json()]
        self.assertEqual(ids, [newer.pk, self.log.pk])

    def test_filter_by_status(self):
        other = SuspiciousRequest.objects.create(
            user=self.user, arguments=["x"], status="flagged"
        )
        self.as_user(self.mod_token)
        rows = self.client.get(reverse(self.url), {"status": "flagged"}).json()
        self.assertEqual([r["id"] for r in rows], [other.pk])

    def test_invalid_status_filter_is_400(self):
        self.as_user(self.mod_token)
        response = self.client.get(reverse(self.url), {"status": "nope"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.json())


class ReviewTests(ModerationAPITestCase):
    def test_flag_updates_log_and_bans_user(self):
        response = self.review(self.log, "flagged")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "flagged")
        self.assertEqual(response.json()["status_display"], "Flagged")
        self.log.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(self.log.status, "flagged")
        self.assertTrue(self.user.is_banned)

    def test_clear_updates_log_and_lifts_ban(self):
        self.user.is_banned = True
        self.user.save()
        response = self.review(self.log, "cleared")
        self.assertEqual(response.status_code, 200)
        self.log.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(self.log.status, "cleared")
        self.assertFalse(self.user.is_banned)

    def test_moderators_cannot_be_banned(self):
        own_log = SuspiciousRequest.objects.create(user=self.moderator, arguments=["q"])
        self.assertEqual(self.review(own_log, "flagged").status_code, 200)
        self.moderator.refresh_from_db()
        self.assertFalse(self.moderator.is_banned)

    def test_invalid_status_is_400_and_changes_nothing(self):
        for bad in ("waiting", "banana", ""):
            response = self.review(self.log, bad)
            self.assertEqual(response.status_code, 400, bad)
        self.log.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(self.log.status, "waiting")
        self.assertFalse(self.user.is_banned)

    def test_missing_status_is_400(self):
        self.as_user(self.mod_token)
        response = self.client.post(
            reverse("moderation:api_log_review", args=[self.log.pk]), {}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_regular_user_gets_403_and_nothing_changes(self):
        response = self.review(self.log, "flagged", token=self.user_token)
        self.assertEqual(response.status_code, 403)
        self.log.refresh_from_db()
        self.assertEqual(self.log.status, "waiting")

    def test_anonymous_gets_401(self):
        response = self.client.post(
            reverse("moderation:api_log_review", args=[self.log.pk]),
            {"status": "flagged"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_unknown_log_is_404(self):
        self.as_user(self.mod_token)
        response = self.client.post(
            reverse("moderation:api_log_review", args=[999999]),
            {"status": "flagged"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_get_is_not_allowed(self):
        self.as_user(self.mod_token)
        response = self.client.get(reverse("moderation:api_log_review", args=[self.log.pk]))
        self.assertEqual(response.status_code, 405)


class BanEnforcementTests(ModerationAPITestCase):
    def test_flagged_users_existing_token_stops_working(self):
        self.as_user(self.user_token)
        self.assertEqual(self.client.get(reverse("api_saved_recipe_list")).status_code, 200)

        self.review(self.log, "flagged")

        self.as_user(self.user_token)
        response = self.client.get(reverse("api_saved_recipe_list"))
        self.assertEqual(response.status_code, 401)
        self.assertIn("banned", response.json()["detail"])

    def test_clearing_restores_access_without_logging_in_again(self):
        self.review(self.log, "flagged")
        self.review(self.log, "cleared")
        self.as_user(self.user_token)
        self.assertEqual(self.client.get(reverse("api_saved_recipe_list")).status_code, 200)

    def test_banned_user_cannot_log_in(self):
        self.user.is_banned = True
        self.user.save()
        response = self.client.post(
            reverse("api_token_auth"),
            {"username": "testuser", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.json()["non_field_errors"], ["This account has been banned."]
        )

    def test_normal_login_still_returns_a_token(self):
        response = self.client.post(
            reverse("api_token_auth"),
            {"username": "testuser", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"token": self.user_token.key})

    def test_wrong_password_is_still_400_with_non_field_errors(self):
        response = self.client.post(
            reverse("api_token_auth"),
            {"username": "testuser", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.json())


class SearchLoggingEndToEndTests(ModerationAPITestCase):
    """A suspicious search through the real API shows up for the moderator."""

    def test_suspicious_search_is_logged_and_visible_to_moderators(self):
        SuspiciousRequest.objects.all().delete()

        self.as_user(self.user_token)
        search = self.client.get(
            reverse("recipefinder:api_show_recipes"), {"ingredients": "bcdfg"}
        )
        self.assertEqual(search.status_code, 200)
        self.assertEqual(SuspiciousRequest.objects.count(), 1)

        self.as_user(self.mod_token)
        rows = self.client.get(reverse("moderation:api_logs")).json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["username"], "testuser")
        self.assertEqual(rows[0]["arguments"], ["bcdfg"])
        self.assertEqual(rows[0]["status"], "waiting")