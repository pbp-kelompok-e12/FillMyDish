from django.db import transaction

from .models import SuspiciousRequest


@transaction.atomic
def apply_review(log, status):
    """
    Record a moderator's decision and update the reported user's ban flag.

    Same rules as the website's review view: flagging bans the user (unless
    they are a moderator), clearing lifts the ban.
    """
    log.status = status
    log.save(update_fields=["status"])

    user = log.user
    if status == SuspiciousRequest.Status.FLAGGED:
        user.is_banned = not user.is_moderator
    elif status == SuspiciousRequest.Status.CLEARED:
        user.is_banned = False
    user.save(update_fields=["is_banned"])
    return log