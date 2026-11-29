"""Human-friendly formatting for dates and numbers shown in the UI."""

from __future__ import annotations

from datetime import datetime, timezone

from app.auth import parse_timestamp


def humanise_timestamp(value: str | None) -> str:
    """Turn a stored ISO timestamp into "3 hours ago" / "12 Mar 2026"."""
    if not value:
        return "Just now"
    try:
        moment = parse_timestamp(value)
    except (TypeError, ValueError):
        return "Unknown date"
    delta_seconds = (datetime.now(timezone.utc) - moment).total_seconds()
    if delta_seconds < 0:
        return "Just now"
    minutes = delta_seconds / 60
    if minutes < 1:
        return "Just now"
    if minutes < 60:
        return f"{int(minutes)} min ago"
    hours = minutes / 60
    if hours < 24:
        hour_count = int(hours)
        return f"{hour_count} hour{'s' if hour_count != 1 else ''} ago"
    days = int(hours / 24)
    if days == 1:
        return "Yesterday"
    if days < 7:
        return f"{days} days ago"
    return moment.strftime("%d %b %Y")


def format_score(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f}"


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    if count == 1:
        return f"{count} {singular}"
    return f"{count} {plural_form or singular + 's'}"
