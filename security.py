"""Small, dependency-free protections: safe headers, same-origin check for writes, rate limits, password rules."""
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import request, jsonify, current_app


class RateLimiter:
    """Remembers recent events in memory. Fine for one server process; resets when the app restarts."""
    def __init__(self):
        self.events, self.lock = defaultdict(deque), threading.Lock()

    def _recent(self, key, window):
        q, now = self.events[key], time.time()
        while q and q[0] <= now - window:
            q.popleft()
        return q

    def blocked(self, key, limit, window):
        with self.lock:
            return len(self._recent(key, window)) >= limit

    def add(self, key, window):
        with self.lock:
            self._recent(key, window).append(time.time())
            if len(self.events) > 20000:                    # keep memory bounded
                for k in [k for k, q in self.events.items() if not q][:10000]:
                    del self.events[k]

    def allow(self, key, limit, window):
        """Counts this attempt and says whether it is within the limit."""
        if self.blocked(key, limit, window):
            return False
        self.add(key, window)
        return True

    def clear(self, key):
        with self.lock:
            self.events.pop(key, None)


limiter = RateLimiter()


def client_ip():
    if current_app.config.get("TRUST_PROXY"):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


COMMON_PASSWORDS = {
    "password", "password1", "password12", "password123", "12345678", "123456789", "1234567890", "qwerty123",
    "qwertyuiop", "iloveyou", "11111111", "00000000", "abc12345", "admin123", "welcome1", "welcome123", "letmein1",
    "bespren1", "bespren123", "studyhub", "student123", "football1", "superman1", "princess1", "samsung1",
}


def password_problem(password, email="", name="", strict=False):
    """Returns a message if the password is not acceptable, else None. 'strict' adds the common-password checks."""
    if len(password) < 8:
        return "Use a password of at least 8 characters."
    if len(password) > 200:
        return "That password is too long."
    if not strict:
        return None
    low = password.lower()
    local = email.split("@")[0].lower()
    if low in COMMON_PASSWORDS or len(set(low)) <= 2:
        return "That password is too easy to guess. Try a longer one with different words or numbers."
    if (len(local) >= 4 and local in low) or (len(name) >= 4 and name.lower().replace(" ", "") in low.replace(" ", "")):
        return "Your password shouldn't contain your name or email."
    return None


def init_security(app):
    @app.before_request
    def same_origin_for_writes():
        """Browsers send an Origin (or Referer) header on writes. If it names another site, refuse."""
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        source = request.headers.get("Origin") or request.headers.get("Referer") or ""
        if not source:
            return None                                    # not a browser (scripts, tests)
        host = urlparse(source).netloc.lower()
        allowed = {request.host.lower(), *current_app.config.get("ALLOWED_HOSTS", ())}
        if host not in allowed:
            return jsonify(error="That request came from another website, so it was blocked."), 403
        return None

    @app.after_request
    def safe_headers(response):
        h = response.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Referrer-Policy", "same-origin")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if current_app.config.get("PRODUCTION"):
            h.setdefault("Strict-Transport-Security", "max-age=31536000")
        # pages and data about a person must never be kept by shared computers or proxies
        if response.mimetype in ("text/html", "application/json") and "Cache-Control" not in h:
            h["Cache-Control"] = "no-store"
        return response
