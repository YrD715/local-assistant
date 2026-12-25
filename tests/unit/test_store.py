import sqlite3

import pytest

from local_assistant.core.store import SessionStore


def test_restart_and_delete(tmp_path):
    path = tmp_path / "knowledge.db"
    store = SessionStore(path)
    session = store.create("Example", ("example",))
    store.add_question(session, "How does it work?")
    store.close()
    store = SessionStore(path)
    assert store.matching(("example",)) == session
    assert store.questions(session) == ["How does it work?"]
    store.delete(session.id)
    assert store.get(session.id) is None
    assert store.conn.execute("SELECT count(*) FROM messages").fetchone() == (0,)
    store.close()


def test_private_never_persisted(tmp_path):
    store = SessionStore(tmp_path / "knowledge.db")
    session = store.create("private target", ("private path",), private=True)
    with pytest.raises(ValueError):
        store.add_question(session, "private question")
    assert store.recent() == []
    assert store.conn.execute("SELECT count(*) FROM messages").fetchone() == (0,)
    store.close()


def test_newer_schema_preserved(tmp_path):
    path = tmp_path / "knowledge.db"
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA user_version=99")
    conn.close()
    with pytest.raises(ValueError):
        SessionStore(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (99,)
    conn.close()
