"""The two secrets the server keeps: the key that encrypts EduPage passwords at rest, and the
random session cookies (only their SHA-256 is stored, so a copied database opens no session).

The key comes from ABI_SECRET_KEY (a Fernet key) or, when unset, from <data>/secret.key, created
on first start with owner-only permissions. Keep it out of backups that leave the server: with
the database alone the passwords cannot be read.
"""
import hashlib
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class Vault:
    def __init__(self, data_dir):
        key = os.environ.get("ABI_SECRET_KEY", "").strip().encode()
        if not key:
            path = Path(data_dir) / "secret.key"
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(Fernet.generate_key())
            key = path.read_bytes().strip()
        self.fernet = Fernet(key)

    def seal(self, text):
        return self.fernet.encrypt(text.encode("utf-8")).decode("ascii")

    def open(self, token):
        """The password, or None when it was sealed with another key."""
        try:
            return self.fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, AttributeError):
            return None


def new_token():
    return secrets.token_urlsafe(32)


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
