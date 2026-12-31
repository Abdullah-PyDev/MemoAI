import sqlite3
import os
import json
import uuid
class Database:

    def __init__(self):
        from pathlib import Path

        # MEMOAI_DB_PATH lets tests (or another deployment) use a different database file
        DB_PATH = Path(
            os.environ.get("MEMOAI_DB_PATH")
            or Path(__file__).resolve().parents[2] / "memoai.db"
        )

        self.connection = sqlite3.connect(DB_PATH,check_same_thread=False)
    
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()
        
        self.cursor.execute("PRAGMA foreign_keys = ON")
        self.create_tables()
        print("Database Connected")
    def create_tables(self):
        self.cursor.execute("PRAGMA foreign_keys = ON")
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                pages INTEGER NOT NULL,
                text TEXT NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )

        """)
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            active_document_id TEXT
        )
        """)
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT,
            document_id TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (document_id)
                REFERENCES documents(id)
        )
        """)
        # Older databases were created before citations existed; add the column in place.
        columns = [row["name"] for row in self.cursor.execute("PRAGMA table_info(chat_history)")]
        if "sources" not in columns:
            self.cursor.execute("ALTER TABLE chat_history ADD COLUMN sources TEXT")
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS semantic_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id TEXT NOT NULL,
            question TEXT NOT NULL,
            embedding BLOB NOT NULL,
            answer TEXT NOT NULL,
            sources TEXT,
            characters INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (document_id)
                REFERENCES documents(id)
                ON DELETE CASCADE
        )
        """)
        self.connection.commit()
    def store_document(self,document_id,filename,pages,text):
        self.cursor.execute("""
        INSERT INTO documents (id,filename,pages,text)
        VALUES (?,?,?,?)
        """,
        (document_id,filename,pages,text)
        )
        self.connection.commit()
    
    def update_conversation_title(self, conversation_id, title):
        self.cursor.execute(
            """
            UPDATE conversations
            SET title = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (title, conversation_id)
        )

        self.connection.commit()
    def store_history(self,conversation_id,document_id,question,answer,sources=None):
        self.cursor.execute("""
            INSERT INTO chat_history (conversation_id,document_id,question,answer,sources)
            VALUES (?,?,?,?,?)
            """,
            (conversation_id,document_id,question,answer,json.dumps(sources) if sources else None)
            )
            
        self.connection.commit()

    def store_semantic_cache(self, document_id, question, embedding_bytes, answer, sources=None, characters=0):
        self.cursor.execute(
            """
            INSERT INTO semantic_cache (document_id, question, embedding, answer, sources, characters)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                question,
                embedding_bytes,
                answer,
                json.dumps(sources) if sources else None,
                characters,
            ),
        )
        self.connection.commit()

    def get_semantic_cache_entries(self, document_id):
        self.cursor.execute(
            """
            SELECT id, question, embedding, answer, sources, characters
            FROM semantic_cache
            WHERE document_id = ?
            """,
            (document_id,),
        )
        return self.cursor.fetchall()

    def show_documents(self):
        self.cursor.execute("SELECT * FROM documents")
        for row in self.cursor.fetchall():
         print(dict(row))
        
    def show_history(self):
        self.cursor.execute("SELECT * FROM chat_history")
        for row in self.cursor.fetchall():
            print(dict(row))
        
    def get_document(self, document_id):
        print("LOOKING FOR DOCUMENT:", document_id)
        self.cursor.execute(
            """
            SELECT * FROM documents
            WHERE id = ?
            """,
            (document_id,)
        )
        
        document = self.cursor.fetchone()
        print("DOCUMENT FOUND:", document)

        return document
    def create_conversation(self,title="New Conversation"):
        active_document_id = None
        conversation_id = str(uuid.uuid4())
        self.cursor.execute("""
            INSERT INTO conversations (id,title,active_document_id)
            VALUES (?,?,?)
            """,
            (conversation_id,title,active_document_id)
        )
        self.connection.commit()
        return conversation_id
    def get_conversations(self):
            self.cursor.execute("""
                SELECT * FROM conversations
                ORDER BY updated_at DESC
            """)
            conversations = self.cursor.fetchall()
            return conversations
    def set_active_document(self, conversation_id, document_id):
        self.cursor.execute("""
            UPDATE conversations
            SET active_document_id = ?
            WHERE id = ?
        """, (
            document_id,
            conversation_id
        ))

        self.connection.commit()


    def get_conversation(self, conversation_id):
        self.cursor.execute("""
            SELECT * FROM conversations
            WHERE id = ?
        """, (conversation_id,))

        conversation = self.cursor.fetchone()

        return conversation
    def get_active_document_id(self,conversation_id):
        self.cursor.execute("""
            SELECT active_document_id
            FROM conversations
            WHERE id = ?
        """, (conversation_id,)
        )
        row = self.cursor.fetchone()
        if row:
            return row["active_document_id"]
        return None
    def get_conversation_messages(self,conversation_id):
        self.cursor.execute(
        """
        SELECT * FROM chat_history
        WHERE conversation_id = ?
        ORDER BY created_at ASC
        """,
        (conversation_id,)
        )
        messages = []
        for row in self.cursor.fetchall():
            message = dict(row)
            message["sources"] = json.loads(message["sources"]) if message.get("sources") else []
            messages.append(message)
        return messages
    def get_history(self, conversation_id):
    
            self.cursor.execute(
                """
                SELECT * FROM chat_history
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id,)
            )
    
            history = self.cursor.fetchall()
    
            return history
    def format_history(self, history):
        history_text = ""

        for chat in history:
            history_text += f"User: {chat['question']}\n"
            history_text += f"Assistant: {chat['answer']}\n\n"

        return history_text
    def delete_conversation(self,conversation_id):
        self.cursor.execute("""
                DELETE FROM conversations
                WHERE id = ?
               """,(conversation_id,))
        self.connection.commit()
        #return true if conversation deleted
        return self.cursor.rowcount > 0
database = Database()