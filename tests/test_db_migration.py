import sqlite3


def test_old_database_gets_the_sources_column(tmp_path, monkeypatch):
    """A database created before citations existed must be upgraded in place."""
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT, active_document_id TEXT,
                                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE documents (id TEXT PRIMARY KEY, filename TEXT, pages INTEGER, text TEXT,
                                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT,
                                   document_id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
                                   created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO conversations (id, title) VALUES ('c1', 'old');
        INSERT INTO documents (id, filename, pages, text) VALUES ('d1', 'a.pdf', 1, 't');
        INSERT INTO chat_history (conversation_id, document_id, question, answer) VALUES ('c1', 'd1', 'q', 'a');
    """)
    connection.commit()
    connection.close()
    monkeypatch.setenv("MEMOAI_DB_PATH", str(path))

    from app.db.db import Database

    upgraded = Database()

    messages = upgraded.get_conversation_messages("c1")
    assert messages[0]["question"] == "q"
    assert messages[0]["sources"] == []
