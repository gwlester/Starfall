"""Passwords, sessions and the system-password check for the first user (ToDo R26-2, R26-3).

Game passwords are stored as salted PBKDF2-SHA256 hashes. The first user may instead sign in with their Linux
password, checked through PAM (the same check `login` makes); that is local only and never used on AWS.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import hmac
import os
import re
import secrets
import time

ITERATIONS = 240_000
# A session ends after SESSION_IDLE_MINUTES without activity (each action pushes the end back), and in any case
# SESSION_MAX_HOURS after sign-in. Then the player signs in again and lands on the lobby.
SESSION_IDLE_MINUTES = int(os.environ.get("STARFALL_SESSION_MINUTES", "15"))
SESSION_MAX_HOURS = 12
ROLES = ("join", "view", "creator", "admin")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{2,23}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${dk.hex()}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algo, iters, salt, want = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
    return hmac.compare_digest(dk.hex(), want)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_session(user: str, guest: bool = False) -> dict:
    """A guest has no password to sign in again with, so a guest's session lasts while the guest does: it ends
    GUEST_DAYS after the last action."""
    now = time.time()
    idle, most = (GUEST_DAYS * 86400, 10 * 365 * 86400) if guest else (SESSION_IDLE_MINUTES * 60, SESSION_MAX_HOURS * 3600)
    s = {"token": new_token(), "user": user.lower(), "created": now, "expires": now + idle, "max": now + most}
    if guest:
        s["guest"] = True
    return s


def touch(s: dict, now: float) -> bool:
    """Push the idle end back after an action. Returns True if the record changed enough to be worth saving."""
    if s.get("guest"):
        new = now + GUEST_DAYS * 86400
        if new - s["expires"] < 3600:
            return False
        s["expires"] = new
        return True
    new = min(now + SESSION_IDLE_MINUTES * 60, s.get("max", now))
    if new - s["expires"] < 30:                     # do not rewrite the record on every click
        return False
    s["expires"] = new
    return True


GUEST_PREFIX = "guest-"
RESERVED = {"starfall", "sunbarons", "sun-barons", "sun.barons", "sun_barons", "admin", "system", "former-player"}
GUEST_DAYS = 7                  # a guest unused this long is deleted, with their lessons


def check_name(name: str) -> str | None:
    if not NAME_RE.match(name or ""):
        return "user name: 3 to 24 letters, digits, '.', '_' or '-', starting with a letter"
    if name.lower().startswith(GUEST_PREFIX):
        return "user name: names starting with 'guest-' are kept for guests"
    if name.lower() in RESERVED:
        return "user name: that name is kept for the game itself"
    return None


def check_new_password(pw: str) -> str | None:
    if len(pw or "") < MIN_PASSWORD:
        return f"password: at least {MIN_PASSWORD} characters"
    return None


# -- PAM (Linux system password) ---------------------------------------------------------------------

class _PamMessage(ctypes.Structure):
    _fields_ = [("msg_style", ctypes.c_int), ("msg", ctypes.c_char_p)]


class _PamResponse(ctypes.Structure):
    _fields_ = [("resp", ctypes.c_char_p), ("resp_retcode", ctypes.c_int)]


_CONV_FUNC = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(_PamMessage)),
                              ctypes.POINTER(ctypes.POINTER(_PamResponse)), ctypes.c_void_p)


class _PamConv(ctypes.Structure):
    _fields_ = [("conv", _CONV_FUNC), ("appdata_ptr", ctypes.c_void_p)]


PAM_PROMPT_ECHO_OFF = 1


def system_password_ok(user: str, password: str, service: str = "login") -> bool:
    """Check a Linux account password through PAM. A normal (non-root) process can check only the account it runs
    as, which is exactly the first user's case. Returns False when PAM is not available."""
    path_pam = ctypes.util.find_library("pam")
    path_c = ctypes.util.find_library("c")
    if not path_pam or not path_c:
        return False
    libpam, libc = ctypes.CDLL(path_pam), ctypes.CDLL(path_c)
    libc.calloc.restype = ctypes.c_void_p
    libc.calloc.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
    libc.strdup.restype = ctypes.c_void_p
    libc.strdup.argtypes = [ctypes.c_char_p]
    libpam.pam_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(_PamConv), ctypes.POINTER(ctypes.c_void_p)]
    libpam.pam_authenticate.argtypes = [ctypes.c_void_p, ctypes.c_int]
    libpam.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]
    pw = password.encode()

    @_CONV_FUNC
    def conv(n, msgs, resp, _data):
        arr = libc.calloc(n, ctypes.sizeof(_PamResponse))          # PAM frees this and the strings in it
        resp[0] = ctypes.cast(arr, ctypes.POINTER(_PamResponse))
        for i in range(n):
            if msgs[i].contents.msg_style == PAM_PROMPT_ECHO_OFF:
                resp.contents[i].resp = ctypes.cast(libc.strdup(pw), ctypes.c_char_p)
                resp.contents[i].resp_retcode = 0
        return 0

    handle = ctypes.c_void_p()
    c = _PamConv(conv, None)
    if libpam.pam_start(service.encode(), user.encode(), ctypes.byref(c), ctypes.byref(handle)) != 0:
        return False
    try:
        return libpam.pam_authenticate(handle, 0) == 0
    finally:
        libpam.pam_end(handle, 0)
