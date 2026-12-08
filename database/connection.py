"""
connection.py
KampusKar - PostgreSQL connection (psycopg2)

DatabaseConnection opens ONE connection for the whole application and offers
small helper methods so that the rest of the program never writes connection
code again. Every change is done inside a transaction: COMMIT if it works,
ROLLBACK if anything fails.
"""

from contextlib import contextmanager

import psycopg2
import psycopg2.extras

from config import load_db_settings


class DatabaseError(Exception):
    """A database problem explained in plain words for the user."""


class DatabaseConnection:

    # Class attribute: the single shared connection object (singleton)
    _instance = None

    def __init__(self, settings=None):
        # Private attributes
        self.__settings = settings or load_db_settings()
        self.__conn = None

    # Class method: always return the same DatabaseConnection object
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls, settings=None):
        """Close the old connection and use new settings (from the login screen)."""
        if cls._instance is not None:
            cls._instance.close()
        cls._instance = cls(settings)
        return cls._instance

    @property
    def is_connected(self):
        return self.__conn is not None and self.__conn.closed == 0

    @property
    def database_name(self):
        return self.__settings["dbname"]

    def connect(self):
        if self.is_connected:
            return self.__conn
        try:
            self.__conn = psycopg2.connect(connect_timeout=5, **self.__settings)
        except psycopg2.OperationalError as exc:
            raise DatabaseError(
                "Could not connect to PostgreSQL. Check that the server is running and that the "
                f"database '{self.__settings['dbname']}' exists.\n\nDetails: {str(exc).strip()}"
            ) from None
        return self.__conn

    def close(self):
        if self.is_connected:
            self.__conn.close()
        self.__conn = None

    @contextmanager
    def transaction(self):
        """BEGIN ... COMMIT, or ROLLBACK if an error happens inside the block."""
        conn = self.connect()
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            yield cursor
            conn.commit()
        except psycopg2.Error as exc:
            conn.rollback()
            raise DatabaseError(DatabaseConnection.friendly_error(exc)) from None
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

    # ---- helper methods used by the repositories ----
    def fetch_all(self, sql, params=None):
        with self.transaction() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]

    def fetch_one(self, sql, params=None):
        with self.transaction() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return dict(row) if row else None

    def execute(self, sql, params=None):
        """Run INSERT / UPDATE / DELETE / CALL. Returns the RETURNING row if there is one."""
        with self.transaction() as cur:
            cur.execute(sql, params)
            if cur.description:
                row = cur.fetchone()
                return dict(row) if row else None
            return cur.rowcount

    # Static method: turn a psycopg2 error into a sentence any user can understand
    @staticmethod
    def friendly_error(exc):
        diag = getattr(exc, "diag", None)
        primary = (diag.message_primary if diag and diag.message_primary else str(exc)).strip()
        code = getattr(exc, "pgcode", None)
        if code == "23505":
            detail = diag.message_detail if diag and diag.message_detail else ""
            return f"This record already exists. {detail}".strip()
        if code == "23503":
            return "This record is linked to other records (or points to a record that does not exist), so the change was refused."
        if code == "23514":
            return f"A value is not allowed by the database rules ({diag.constraint_name if diag else 'check'})."
        return primary
