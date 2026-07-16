# database.py

import sqlite3
from contextlib import contextmanager





class Database:
    def __init__(self, db_path):
        self.db_path = db_path
        self.test = None

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()

    def fetch_one(self, query, params=()):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            return cur.fetchone()

    def fetch_all(self, query, params=()):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            return cur.fetchall()

    def execute(self, query, params=()):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            conn.commit()

    def executemany(self, query, param_list):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.executemany(query, param_list)
            conn.commit()            


class Database_Selected: #database.py
    def __init__(self):
        self.DB_PATHS = {
            "agentic": r"C:\xampp\htdocs\agentic_ticketing\agentic.db",
            "northwind": r"C:\xampp\htdocs\agentic_ticketing\northwind.sqlite3",
            "healthcare": r"C:\xampp\htdocs\agentic_ticketing\healthcare_normalized.db",
        }

    # Sample use
    # db = Database_Selected()
    # rows = db.fetch_all("SELECT * FROM users",db_key="northwind")
  

    @contextmanager
    def connect(self, db_key):
        db_key = db_key.lower().strip()
        
        if db_key not in self.DB_PATHS:
            raise KeyError(f"Unknown database key: {db_key}")
        db_path = self.DB_PATHS[db_key]
        conn = sqlite3.connect(db_path)
        try:
            yield conn
        finally:
            conn.close()

    def fetch_one(self, query, db_key, params=()):
        with self.connect(db_key) as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            return cur.fetchone()

        
    def fetch_all(self, query, db_key, params=()):
        with self.connect(db_key) as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            return cur.fetchall()

    def execute(self, query, db_key, params=()):
        with self.connect(db_key) as conn:
            cur = conn.cursor()
            cur.execute(query, params)
            conn.commit()

    def executemany(self, query, db_key, param_list):
        with self.connect(db_key) as conn:
            cur = conn.cursor()
            cur.executemany(query, param_list)
            conn.commit()                    

"""
class DatabaseManager:
    def __init__(self, db_paths):
        if not db_paths:
            raise ValueError("db_paths cannot be empty.")

        self._databases = {}

        for key, path in db_paths.items():
            self._databases[key] = Database(path)

    def get(self, db_key):
        if db_key not in self._databases:
            raise KeyError(f"Database key '{db_key}' not found.")

        return self._databases[db_key]

    def has(self, db_key):
        return db_key in self._databases

    def keys(self):
        return self._databases.keys()            
"""        