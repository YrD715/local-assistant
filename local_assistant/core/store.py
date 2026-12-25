"""Small transactional session store; future knowledge migrations build on this."""

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 1
MAX_QUESTION = 16000
MAX_HISTORY = 100


def now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class Session:
    id: str
    title: str
    paths: tuple[str, ...]
    private: bool = False


class SessionStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, timeout=0.5)
        try:
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA secure_delete=ON")
            version = self.conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise ValueError("Database is from a newer version; original preserved")
            if version == 0:
                self.conn.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE sessions (
                        id TEXT PRIMARY KEY, title TEXT NOT NULL,
                        paths_json TEXT NOT NULL, updated_at TEXT NOT NULL
                    );
                    CREATE TABLE messages (
                        id INTEGER PRIMARY KEY,
                        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                        role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                        content TEXT NOT NULL, created_at TEXT NOT NULL
                    );
                    CREATE INDEX messages_session ON messages(session_id, id);
                    PRAGMA user_version=1;
                    COMMIT;
                """)
            self.conn.execute("PRAGMA journal_mode=WAL")
        except Exception:
            self.conn.close()
            raise

    def close(self) -> None:
        self.conn.close()

    @staticmethod
    def _decode(row: tuple) -> Session:
        return Session(row[0], row[1], tuple(json.loads(row[2])))

    def recent(self) -> list[Session]:
        rows = self.conn.execute(
            "SELECT id,title,paths_json FROM sessions ORDER BY updated_at DESC LIMIT 100"
        )
        return [self._decode(row) for row in rows]

    def get(self, session_id: str) -> Session | None:
        row = self.conn.execute(
            "SELECT id,title,paths_json FROM sessions WHERE id=?", (session_id,)
        ).fetchone()
        return self._decode(row) if row else None

    def create(self, title: str, paths: tuple[str, ...], private: bool = False) -> Session:
        session = Session(uuid.uuid4().hex, title[:200], paths, private)
        if not private:
            with self.conn:
                self.conn.execute(
                    "INSERT INTO sessions VALUES (?,?,?,?)",
                    (session.id, session.title, json.dumps(paths), now()),
                )
        return session

    def matching(self, paths: tuple[str, ...]) -> Session | None:
        if not paths:
            return None
        row = self.conn.execute(
            "SELECT id,title,paths_json FROM sessions WHERE paths_json=? "
            "ORDER BY updated_at DESC LIMIT 1", (json.dumps(paths),)
        ).fetchone()
        return self._decode(row) if row else None

    def questions(self, session: Session) -> list[str]:
        if session.private:
            return []
        rows = self.conn.execute(
            "SELECT content FROM messages WHERE session_id=? AND role='user' "
            "ORDER BY id DESC LIMIT ?", (session.id, MAX_HISTORY)
        ).fetchall()
        return [row[0] for row in reversed(rows)]

    def add_question(self, session: Session, question: str) -> None:
        if session.private:
            raise ValueError("Private content must not be written to the database")
        if not question.strip() or len(question) > MAX_QUESTION:
            raise ValueError("Question must contain 1–16000 characters")
        with self.conn:
            self.conn.execute(
                "INSERT INTO messages(session_id,role,content,created_at) VALUES (?,?,?,?)",
                (session.id, "user", question, now()),
            )
            self.conn.execute(
                "UPDATE sessions SET updated_at=? WHERE id=?", (now(), session.id)
            )

    def messages(self, session: Session) -> list[tuple[str, str]]:
        if session.private:
            return []
        rows = self.conn.execute(
            "SELECT role,content FROM messages WHERE session_id=? "
            "ORDER BY id DESC LIMIT ?", (session.id, MAX_HISTORY)
        ).fetchall()
        return list(reversed(rows))

    def add_answer(self, session: Session, answer: str) -> None:
        if session.private or not answer.strip() or len(answer) > 100000:
            raise ValueError("Invalid persisted answer")
        with self.conn:
            self.conn.execute(
                "INSERT INTO messages(session_id,role,content,created_at) VALUES (?,?,?,?)",
                (session.id, "assistant", answer, now()),
            )
            self.conn.execute(
                "UPDATE sessions SET updated_at=? WHERE id=?", (now(), session.id)
            )

    def delete(self, session_id: str) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))
