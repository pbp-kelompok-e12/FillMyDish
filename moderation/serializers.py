from rest_framework import serializers

from .models import SuspiciousRequest


class SuspiciousRequestSerializer(serializers.ModelSerializer):
    """One entry of the moderation log (what each card on the web shows)."""

    username = serializers.CharField(source="user.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SuspiciousRequest
        fields = ["id", "username", "arguments", "status", "status_display"]
        read_only_fields = fields


class ReviewSerializer(serializers.Serializer):
    """Body of a review: a moderator clears or flags a request."""

    status = serializers.ChoiceField(
        choices=[
            SuspiciousRequest.Status.CLEARED.value,
            SuspiciousRequest.Status.FLAGGED.value,
        ]
    )