import sqlite3
from pathlib import Path
from src.config import DB_PATH
import datetime

class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.create_tables()

    def create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS downloads (
                image_id TEXT PRIMARY KEY,
                path TEXT,
                collection_id TEXT,
                downloaded_at TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS collections (
                id INTEGER PRIMARY KEY,
                username TEXT,
                label TEXT,
                sync_path TEXT,
                active BOOLEAN DEFAULT 1
            )
        ''')
        # Settings table for key/value storage
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        self.conn.commit()

    def image_exists(self, image_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT 1 FROM downloads WHERE image_id = ?', (image_id,))
        return cursor.fetchone() is not None

    def get_image_path(self, image_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT path FROM downloads WHERE image_id = ?', (image_id,))
        result = cursor.fetchone()
        return result[0] if result else None

    def add_download(self, image_id, path, collection_id=None):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO downloads (image_id, path, collection_id, downloaded_at)
            VALUES (?, ?, ?, ?)
        ''', (image_id, str(path), collection_id, datetime.datetime.now()))
        self.conn.commit()

    def get_setting(self, key, default=None):
        cursor = self.conn.cursor()
        cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
        result = cursor.fetchone()
        return result[0] if result else default

    def set_setting(self, key, value):
        cursor = self.conn.cursor()
        cursor.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
        self.conn.commit()
    
    def get_collections(self):
        cursor = self.conn.cursor()
        cursor.execute('SELECT id, username, label, sync_path, active FROM collections')
        return [{"id": row[0], "username": row[1], "label": row[2], "sync_path": row[3], "active": bool(row[4])} for row in cursor.fetchall()]

    def add_collection(self, collection_id, username, label, sync_path):
         cursor = self.conn.cursor()
         cursor.execute('INSERT OR REPLACE INTO collections (id, username, label, sync_path) VALUES (?, ?, ?, ?)', (collection_id, username, label, str(sync_path)))
         self.conn.commit()

    def delete_collection(self, collection_id):
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM collections WHERE id = ?', (collection_id,))
        # Also potentially clean up downloads or keep them?
        # For now, just remove the collection record.
        self.conn.commit()
    
    def get_collection_thumbnail(self, collection_id):
        cursor = self.conn.cursor()
        # Get the most recently downloaded image for this collection
        cursor.execute('SELECT path FROM downloads WHERE collection_id = ? ORDER BY downloaded_at DESC LIMIT 1', (collection_id,))
        result = cursor.fetchone()
        return result[0] if result else None

    def close(self):
        self.conn.close()
