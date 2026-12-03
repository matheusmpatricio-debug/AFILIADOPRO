"""skill/database.py - acesso ao SQLite (camada de repositório do agente)."""
import os
import sqlite3
from datetime import datetime

from core.database_manager import DatabaseManager

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "database", "afiliadopro.db",
)


class Repo:
    """Wrapper simplicado do banco de dados para o motor."""

    def __init__(self, db_path=DB_PATH):
        self.db = DatabaseManager(db_path)

    def save_product(self, product):
        self.db.upsert_product(product)

    def save_post(self, post):
        self.db.save_post(post)

    def save_comment(self, comment):
        self.db.save_comment(comment)

    def log(self, level, module, message):
        self.db.log(level, module, message)

    def count_approved(self, min_score=75):
        return len(self.db.get_approved_products(min_score=min_score))

    def close(self):
        self.db.close()


def init_db():
    return DatabaseManager()
