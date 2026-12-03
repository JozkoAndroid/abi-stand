"""Everything the app stores, in one SQLite file (WAL, one writer at a time).

    users     one row per EduPage account that signed in: who it is, the EduPage password
              encrypted (app/vault.py), and how the daily sync went
    sessions  signed-in browsers; only a hash of the cookie is kept
    docs      each user's documents: grades (from EduPage), edits, manual, terms, settings

A user's rows are only ever read by their own id; no query lists another user's grades.
"""
import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,               -- "<subdomain>:<EduPage userid>"
  subdomain TEXT NOT NULL,
  username TEXT NOT NULL,
  name TEXT NOT NULL DEFAULT '',
  password TEXT,                     -- encrypted; NULL once the user stops the sync
  created REAL NOT NULL,
  last_login REAL,
  last_sync REAL,
  last_try REAL,
  last_error TEXT,
  grade_count INTEGER,
  fail_streak INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created REAL NOT NULL,
  last_seen REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS docs (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  data TEXT NOT NULL,
  updated REAL NOT NULL,
  PRIMARY KEY (user_id, name)
);
"""
USER_FIELDS = ("subdomain", "username", "name", "password", "last_login", "last_sync", "last_try",
               "last_error", "grade_count", "fail_streak")


class DB:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.con = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA foreign_keys=ON")
        self.con.executescript(SCHEMA)

    def _q(self, sql, args=()):
        with self.lock:
            return self.con.execute(sql, args)

    # -- users ---------------------------------------------------------------------------
    def user(self, uid):
        row = self._q("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return dict(row) if row else None

    def upsert_user(self, uid, **fields):
        bad = set(fields) - set(USER_FIELDS)
        if bad:
            raise KeyError(bad)
        with self.lock:
            if self.user(uid) is None:
                self._q("INSERT INTO users (id, subdomain, username, created) VALUES (?,?,?,?)",
                        (uid, fields.get("subdomain", ""), fields.get("username", ""), time.time()))
            if fields:
                cols = ", ".join(f"{k}=?" for k in fields)
                self._q(f"UPDATE users SET {cols} WHERE id=?", (*fields.values(), uid))
        return self.user(uid)

    def users_with_password(self):
        return [dict(r) for r in self._q("SELECT * FROM users WHERE password IS NOT NULL ORDER BY id")]

    def delete_user(self, uid):
        """Everything of this user goes: their sessions, grades and settings, the stored password."""
        with self.lock:
            self._q("DELETE FROM docs WHERE user_id=?", (uid,))
            self._q("DELETE FROM sessions WHERE user_id=?", (uid,))
            self._q("DELETE FROM users WHERE id=?", (uid,))

    # -- sessions ------------------------------------------------------------------------
    def add_session(self, token_hash, uid):
        now = time.time()
        self._q("INSERT INTO sessions VALUES (?,?,?,?)", (token_hash, uid, now, now))

    def session_user(self, token_hash, max_age):
        row = self._q("SELECT user_id, last_seen FROM sessions WHERE token_hash=?", (token_hash,)).fetchone()
        if not row:
            return None
        if time.time() - row["last_seen"] > max_age:
            self.drop_session(token_hash)
            return None
        if time.time() - row["last_seen"] > 3600:          # sliding expiry, written at most hourly
            self._q("UPDATE sessions SET last_seen=? WHERE token_hash=?", (time.time(), token_hash))
        return row["user_id"]

    def drop_session(self, token_hash):
        self._q("DELETE FROM sessions WHERE token_hash=?", (token_hash,))

    # -- documents -----------------------------------------------------------------------
    def doc(self, uid, name):
        row = self._q("SELECT data FROM docs WHERE user_id=? AND name=?", (uid, name)).fetchone()
        if not row:
            return None
        try:
            data = json.loads(row["data"])
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def put_doc(self, uid, name, data):
        self._q("INSERT INTO docs VALUES (?,?,?,?) ON CONFLICT(user_id, name) DO UPDATE SET data=excluded.data, "
                "updated=excluded.updated", (uid, name, json.dumps(data, ensure_ascii=False), time.time()))

    def docs(self, uid):
        return {r["name"]: json.loads(r["data"]) for r in self._q("SELECT name, data FROM docs WHERE user_id=?", (uid,))}
