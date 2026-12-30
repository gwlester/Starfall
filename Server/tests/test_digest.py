"""The daily feedback email (app/digest.py): what is sent, to whom, and that trouble never stops the server."""
import smtplib

import pytest

from app import digest
from app.digest import SesMailer, SmtpMailer
from app.service import Service
from app.storage import SqliteStorage

DAY = 86400
NOW = 1_800_000_000.0


class Box:
    def __init__(self, unverified=(), fail=None):
        self.sent, self.unverified, self.fail = [], unverified, fail

    def deliverable(self, a):
        return [x for x in a if x not in self.unverified]

    def send(self, to, subject, text):
        if self.fail:
            raise self.fail
        self.sent.append((to, subject, text))


@pytest.fixture
def svc():
    logs = []
    s = Service(SqliteStorage(":memory:"), log=lambda *a, **k: logs.append((a, k)))
    s.logs = logs
    for name, mail, roles, more in (("boss", "Boss@x.org", ["admin"], {}), ("ann", "ann@x.org", ["join", "admin"], {}),
                                    ("twin", "boss@x.org", ["admin"], {}), ("off", "off@x.org", ["admin"], {"disabled": True}),
                                    ("bare", "", ["admin"], {}), ("dev", "dev@example.invalid", ["admin"], {}),
                                    ("joe", "joe@x.org", ["join"], {})):
        s.store.put_user({"name": name, "email": mail, "roles": roles, "disabled": False, "created": 0, "last_seen": None} | more)
    s.mailer = Box()
    return s


def say(svc, text, **kw):
    svc.feedback(svc.store.get_user("joe"), None, {"kind": "idea", "text": text} | kw)


def test_one_email_to_all_admins_then_only_what_is_new(svc):
    svc.site_url = "https://s.example"
    assert svc.feedback_digest(NOW)["why"] == "nothing new" and not svc.mailer.sent
    say(svc, "more stars", context="page /create")
    say(svc, "fewer clouds")
    assert svc.feedback_digest(NOW) == {"sent": 2}
    (to, subject, text), = svc.mailer.sent
    assert [t.lower() for t in to] == ["ann@x.org", "boss@x.org"]              # once each; not disabled, empty or .invalid
    assert subject == "Sun Barons: 2 new feedback messages"
    assert text.index("more stars") < text.index("fewer clouds") and "page /create" in text and "https://s.example/admin" in text
    say(svc, "third")
    assert svc.feedback_digest(NOW + 60)["why"] == "sent today already"        # a restart does not send again
    assert svc.feedback_digest(NOW + DAY) == {"sent": 1}
    assert "third" in svc.mailer.sent[1][2] and "more stars" not in svc.mailer.sent[1][2]


def test_done_feedback_is_not_sent(svc):
    say(svc, "handled")
    svc.store.set_feedback_done(svc.store.list_feedback()[0]["id"], True)
    assert svc.feedback_digest(NOW)["why"] == "nothing new"


def test_an_error_is_logged_and_the_feedback_goes_next_time(svc, overnight):
    say(svc, "hello")
    svc.mailer.fail = smtplib.SMTPAuthenticationError(535, b"no")
    assert svc.feedback_digest(NOW)["why"] == "failed"
    assert any(a[0] == "feedback_digest_failed" for a, _k in svc.logs)
    overnight(svc, NOW)                                                       # the daily run carries on too
    svc.mailer.fail = None
    assert svc.feedback_digest(NOW + 1) == {"sent": 1}


def test_without_mail_settings_nothing_happens(svc, overnight):
    say(svc, "hello")
    svc.mailer = SmtpMailer.from_env({})
    assert svc.mailer is None and svc.feedback_digest(NOW)["why"] == "no mail settings"
    assert SmtpMailer.from_env({"STARFALL_SMTP_HOST": "h"}) is None            # no sender
    overnight(svc, NOW)
    svc.mailer = SmtpMailer.from_env({"STARFALL_SMTP_HOST": "h", "STARFALL_SMTP_USER": "me@x.org", "STARFALL_SMTP_PORT": "abc"})
    assert svc.feedback_digest(NOW)["why"] == "failed"                         # a wrong setting is an error to log


def test_unverified_admins_are_left_off_and_named(svc):
    say(svc, "hello")
    svc.mailer.unverified = ("ann@x.org",)
    svc.feedback_digest(NOW)
    to, _s, text = svc.mailer.sent[0]
    assert "ann@x.org" not in to and "ann@x.org" in text
    say(svc, "again")
    svc.mailer.deliverable = lambda a: []
    assert svc.feedback_digest(NOW + DAY)["why"] == "no address"


def test_players_words_are_plain_and_bounded(svc):
    say(svc, "a\x1b[31mb\r\nBcc: x@y.z\n" + "z" * 3000, context="page /\nSubject: no")
    for i in range(digest.MAX_ENTRIES + 1):
        say(svc, f"n{i}")
    svc.feedback_digest(NOW)
    text = svc.mailer.sent[0][2]
    assert "\x1b" not in text and "\r" not in text and "    Bcc: x@y.z" in text and "page / Subject: no" in text
    assert "z" * (digest.MAX_TEXT + 1) not in text and "... and 2 more" in text


class FakeSmtp:
    def __init__(self, log, tls):
        self.log, self.tls = log, tls

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def ehlo(self):
        pass

    def has_extn(self, _x):
        return self.tls

    def starttls(self, context):
        if not self.tls:
            raise smtplib.SMTPNotSupportedError("no STARTTLS")
        self.log.append("tls")

    def login(self, u, p):
        self.log.append(("login", u, p))

    def send_message(self, m):
        self.log.append(m)


def test_smtp_encrypts_before_signing_in(monkeypatch):
    env = {"STARFALL_SMTP_HOST": "h", "STARFALL_SMTP_USER": "me@x.org", "STARFALL_SMTP_PASSWORD": "pw"}
    log = []
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: FakeSmtp(log, True))
    SmtpMailer.from_env(env).send(["a@x.org", "b@x.org"], "S", "T\n")
    assert log[:2] == ["tls", ("login", "me@x.org", "pw")] and log[2]["To"] == "a@x.org, b@x.org" and log[2]["From"] == "me@x.org"
    log.clear()
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: FakeSmtp(log, False))
    with pytest.raises(smtplib.SMTPNotSupportedError):
        SmtpMailer.from_env(env).send(["a@x.org"], "S", "T")
    assert not log                                                             # the password never went out


def test_ses_checks_addresses_only_in_the_sandbox():
    class NotFound(Exception):
        pass

    class Ses:
        exceptions = type("E", (), {"NotFoundException": NotFound})
        prod = False
        calls = []

        def get_account(self):
            return {"ProductionAccessEnabled": self.prod}

        def get_email_identity(self, EmailIdentity):
            if EmailIdentity == "new@x.org":
                raise NotFound
            return {"VerifiedForSendingStatus": EmailIdentity == "ok@x.org"}

        def send_email(self, **k):
            self.calls.append(k)

    c = Ses()
    m = SesMailer("starfall@x.org", "us-east-1", c)
    every = ["ok@x.org", "new@x.org", "waiting@x.org"]
    assert m.deliverable(every) == ["ok@x.org"]
    m.send(["ok@x.org"], "S", "T")
    assert c.calls[0]["FromEmailAddress"] == "starfall@x.org" and c.calls[0]["Destination"] == {"ToAddresses": ["ok@x.org"]}
    c.prod = True
    assert m.deliverable(every) == every
