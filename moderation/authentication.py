from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed

BANNED_MESSAGE = "This account has been banned."


class BanAwareTokenAuthentication(TokenAuthentication):
    """
    Same as DRF's TokenAuthentication, but a banned user's token stops working.

    The ban flag is checked on every request, so a flag made on the website
    takes effect in the app immediately, and clearing it restores access
    without the user having to log in again.
    """

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if user.is_banned:
            raise AuthenticationFailed(BANNED_MESSAGE)
        return user, token