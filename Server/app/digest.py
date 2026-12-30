"""Emails to all admins: one a day with the new feedback (nothing new: no email), and one for each new subscription.

The service gets a `mailer`: SesMailer on AWS (woken by a daily EventBridge schedule), SmtpMailer on a server whose
STARFALL_SMTP_* variables are set, or None: no emails. A failed send is logged and nothing else stops; its feedback
goes with the next day's email, because the last id sent is kept only after a send that worked.

Feedback is players' own words: it is sent as plain text, without control characters, and cut to a length.

Mixed into Service: needs self.store, self.log, self.display_of.
"""
from __future__ import annotations

import re
import smtplib
import ssl
import time
from datetime import datetime, timezone
from email.message import EmailMessage

MAX_ENTRIES = 50
MAX_TEXT = 1500
MIN_GAP = 20 * 3600                # at most one email a day, also when a server is restarted often
KINDS = {"bug": "Bug", "idea": "Idea", "rules": "Rules", "other": "Other"}
ADDRESS = re.compile(r"^[^\s@,;<>\"]+@[^\s@,;<>\"]+\.[^\s@,;<>\"]+$")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _clean(s, limit: int) -> str:
    s = CONTROL.sub("", str(s or "").replace("\r\n", "\n"))
    return s if len(s) <= limit else s[:limit] + " [...]"


def _one_line(s, limit: int = 200) -> str:
    return " ".join(_clean(s, limit).split())


class SesMailer:
    """Amazon SES. While the account is in SES's sandbox only verified addresses get mail, and one that is not
    verified fails the whole email: those are left out (and named in it)."""

    def __init__(self, sender: str, region: str, client=None):
        self.sender, self.region, self._client = sender, region, client

    @property
    def client(self):
        if self._client is None:
            import boto3
            self._client = boto3.client("sesv2", region_name=self.region)
        return self._client

    def _verified(self, address: str) -> bool:
        try:
            return bool(self.client.get_email_identity(EmailIdentity=address).get("VerifiedForSendingStatus"))
        except self.client.exceptions.NotFoundException:
            return False

    def deliverable(self, addresses: list[str]) -> list[str]:
        if self.client.get_account().get("ProductionAccessEnabled"):
            return addresses
        return [a for a in addresses if self._verified(a)]

    def send(self, to: list[str], subject: str, text: str) -> None:
        self.client.send_email(FromEmailAddress=self.sender, Destination={"ToAddresses": to},
                               Content={"Simple": {"Subject": {"Data": subject, "Charset": "UTF-8"},
                                                   "Body": {"Text": {"Data": text, "Charset": "UTF-8"}}}})


class SmtpMailer:
    """Any mail account, for a server of your own. Always encrypted when it signs in."""

    def __init__(self, host: str, port: str, user: str, password: str, sender: str):
        self.host, self.port, self.user, self.password, self.sender = host, port, user, password, sender

    @classmethod
    def from_env(cls, env) -> "SmtpMailer | None":
        """None when the settings are not there: then no emails are sent."""
        host, user = env.get("STARFALL_SMTP_HOST", ""), env.get("STARFALL_SMTP_USER", "")
        sender = env.get("STARFALL_SMTP_FROM", "") or user
        if not host or not sender:
            return None
        return cls(host, env.get("STARFALL_SMTP_PORT", "") or "587", user, env.get("STARFALL_SMTP_PASSWORD", ""), sender)

    def deliverable(self, addresses: list[str]) -> list[str]:
        return addresses

    def send(self, to: list[str], subject: str, text: str) -> None:
        m = EmailMessage()
        m["Subject"], m["From"], m["To"] = subject, self.sender, ", ".join(to)
        m.set_content(text)
        port, tls = int(self.port), ssl.create_default_context()
        if port == 465:
            s = smtplib.SMTP_SSL(self.host, port, timeout=30, context=tls)
        else:
            s = smtplib.SMTP(self.host, port, timeout=30)
        with s:
            if port != 465:
                s.ehlo()
                if self.user or s.has_extn("starttls"):      # never a password in the clear: fails if it cannot encrypt
                    s.starttls(context=tls)
            if self.user:
                s.login(self.user, self.password)
            s.send_message(m)


class Digest:
    mailer = None                      # SesMailer, SmtpMailer, or None: no emails
    site_url = ""                      # for the link to the Admin page

    def _admin_addresses(self) -> list[str]:
        out: dict[str, str] = {}
        for u in self.store.list_users():
            mail = (u.get("email") or "").strip()
            if "admin" in u.get("roles", []) and not u.get("disabled") and ADDRESS.match(mail) and not mail.endswith(".invalid"):
                out.setdefault(mail.lower(), mail)
        return sorted(out.values(), key=str.lower)

    def email_admins(self, subject: str, text: str, what: str) -> bool:
        """One email to all admins, now. Never raises: False (and a line in the log) if it did not go out."""
        if self.mailer is None:
            return False
        try:
            to = self.mailer.deliverable(self._admin_addresses())
            if not to:
                self.log(what + "_not_sent", "warning", why="no admin has a usable email address")
                return False
            self.mailer.send(to, _one_line(subject), _clean(text, MAX_TEXT))
            self.log(what, admins=len(to))
            return True
        except Exception as e:                            # noqa: BLE001 - email trouble must not stop the server
            self.log(what + "_failed", "error", error=f"{type(e).__name__}: {e}")
            return False

    def _digest_text(self, items: list[dict], left_out: list[str]) -> str:
        lines = [f"New feedback in Sun Barons: {len(items)}.", ""]
        for f in items[:MAX_ENTRIES]:
            when = datetime.fromtimestamp(f["time"], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            where = f"game {f['game']}" + (f" turn {f['turn']}" if f.get("turn") else "") if f.get("game") else ""
            who = _one_line(self.display_of(f["user"]) or f["user"])
            name = "" if who == f["user"] else f" ({_one_line(f['user'])})"
            about = ", ".join(x for x in (where, _one_line(f.get("context"))) if x)
            lines += [f"{KINDS.get(f.get('kind'), 'Other')} from {who}{name}, {when}" + (f", {about}" if about else ""),
                      *("    " + x for x in _clean(f.get("text"), MAX_TEXT).split("\n")), ""]
        if len(items) > MAX_ENTRIES:
            lines += [f"... and {len(items) - MAX_ENTRIES} more on the Admin page.", ""]
        lines.append(f"All feedback: {self.site_url}/admin" if self.site_url else "All feedback: the Admin page, Feedback.")
        if left_out:
            lines += ["", "Not sent to these admins, whose addresses are not verified with Amazon SES yet: " + ", ".join(left_out)]
        return "\n".join(lines) + "\n"

    def feedback_digest(self, now: float | None = None) -> dict:
        """Send the day's email. Never raises: a problem is logged and the feedback waits for the next run."""
        if self.mailer is None:
            return {"sent": 0, "why": "no mail settings"}
        now = now or time.time()
        try:
            state = self.store.get_setting("feedback_digest") or {}
            if now - state.get("sent_at", 0) < MIN_GAP:
                return {"sent": 0, "why": "sent today already"}
            fresh = [f for f in self.store.list_feedback() if f["id"] > state.get("last_id", 0)]
            items = sorted((f for f in fresh if not f.get("done")), key=lambda f: f["id"])
            if not items:
                return {"sent": 0, "why": "nothing new"}
            admins = self._admin_addresses()
            to = self.mailer.deliverable(admins) if admins else []
            if not to:
                self.log("feedback_digest_not_sent", "warning", why="no admin has a usable email address", admins=len(admins), waiting=len(items))
                return {"sent": 0, "why": "no address"}
            n = len(items)
            self.mailer.send(to, f"Sun Barons: {n} new feedback message{'s' if n > 1 else ''}",
                             self._digest_text(items, [a for a in admins if a not in to]))
            self.store.put_setting("feedback_digest", {"last_id": max(f["id"] for f in fresh), "sent_at": now})
            self.log("feedback_digest", messages=n, admins=len(to))
            return {"sent": n}
        except Exception as e:                            # noqa: BLE001 - email trouble must not stop the server
            self.log("feedback_digest_failed", "error", error=f"{type(e).__name__}: {e}")
            return {"sent": 0, "why": "failed"}
