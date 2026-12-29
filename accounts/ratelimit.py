"""Simple cache-backed rate limit helpers (login / sensitive POSTs)."""

from django.conf import settings
from django.core.cache import cache


def _trusted_proxy_count():
    try:
        return max(int(getattr(settings, "TRUSTED_PROXY_COUNT", 0) or 0), 0)
    except (TypeError, ValueError):
        return 0


def get_client_ip(request):
    """Return the client IP.

    ``X-Forwarded-For`` is read only when ``TRUSTED_PROXY_COUNT`` is greater
    than zero. The address is taken from the trusted (right-hand) end of the
    list, never blindly from the first value a client can spoof.
    """
    remote = (request.META.get("REMOTE_ADDR") or "").strip() or "unknown"
    trusted = _trusted_proxy_count()
    if trusted <= 0:
        return remote

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR") or ""
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if not parts:
        return remote

    # With N trusted proxies, the client is N hops from the right. If the
    # header is shorter than expected, use the left-most remaining hop.
    index = len(parts) - trusted
    if index < 0:
        index = 0
    return parts[index]


def normalise_username(username):
    return (username or "").strip().casefold()


def _user_ip_key(prefix, username, ip):
    return f"{prefix}:userip:{normalise_username(username)}:{ip}"


def _ip_key(prefix, ip):
    return f"{prefix}:ip:{ip}"


def _attempt_window(window):
    if window is not None:
        return window
    return getattr(settings, "LOGIN_ATTEMPT_WINDOW", 300)


def too_many_attempts(request, *, prefix="login", limit=None, window=None, username=""):
    limit = limit if limit is not None else getattr(settings, "LOGIN_ATTEMPT_LIMIT", 5)
    ip_limit = getattr(settings, "LOGIN_IP_ATTEMPT_LIMIT", 20)
    ip = get_client_ip(request)

    if cache.get(_ip_key(prefix, ip), 0) >= ip_limit:
        return True
    if normalise_username(username):
        return cache.get(_user_ip_key(prefix, username, ip), 0) >= limit
    return False


def record_failed_attempt(request, *, prefix="login", window=None, username=""):
    timeout = _attempt_window(window)
    ip = get_client_ip(request)
    keys = [_ip_key(prefix, ip)]
    if normalise_username(username):
        keys.append(_user_ip_key(prefix, username, ip))

    for key in keys:
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=timeout)


def clear_attempts(request, *, prefix="login", username=""):
    """Clear the username+IP counter after a successful login.

    The separate per-IP ceiling is left in place so a successful login cannot
    reset a spray of failures against many accounts from the same address.
    """
    ip = get_client_ip(request)
    if normalise_username(username):
        cache.delete(_user_ip_key(prefix, username, ip))
