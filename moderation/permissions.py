from rest_framework.permissions import BasePermission


class IsModerator(BasePermission):
    """Only logged-in moderators. Anonymous callers get 401, others 403."""

    message = "Moderator access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_moderator or user.is_superuser))