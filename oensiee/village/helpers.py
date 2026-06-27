from datetime import timedelta


def get_display_text(text):
    return {
        "label": text,
    }


def get_display_link(url, text):
    return {
        "href": url,
        "label": text,
    }


def format_timedelta(td: timedelta) -> str:
    """Format a timedelta as a compact human-readable string, e.g. '1h 20m' or '5d 10h 24m'."""
    total_seconds = int(td.total_seconds())
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds:
        parts.append(f"{seconds}s")
    return " ".join(parts) if parts else "0s"
