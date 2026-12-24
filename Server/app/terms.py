"""Terms of service (the text is the client's /terms page). Only on AWS: a server of your own has none.

Amazon's sign-up pages cannot ask for agreement, so the first page after signing in does, and until the player agrees
the API answers nothing else. A new version (change VERSION together with the page's text and date) asks everyone again.
"""
from __future__ import annotations

import time

VERSION = "2026-12-24"
ALLOWED = {"/api/me", "/api/dev/users", "/api/me/terms", "/api/me/claim_guest", "/api/me/delete"}   # before agreeing


class Terms:
    """Mixed into Service, which sets self.terms_version (None: no terms on this server)."""

    def needs_terms(self, u) -> bool:
        return bool(self.terms_version and u and not u.get("guest") and (u.get("terms") or {}).get("version") != self.terms_version)

    def agree_terms(self, u, version: str, ip: str = ""):
        """Keeps the last agreement: the version, when, and from which address."""
        if not self.terms_version:
            return 200, {"ok": True}
        if version != self.terms_version:                # the page was open while the terms changed
            return 200, {"ok": False, "errors": ["the terms have changed: reload the page to read the current ones"]}
        u["terms"] = {"version": version, "at": time.time(), "ip": ip}
        self.store.put_user(u)
        self.log("terms_agreed", user=u["name"], version=version)
        return 200, {"ok": True}
