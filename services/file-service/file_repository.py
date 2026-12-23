"""Database operations scoped to the authenticated owner."""
import os
from pathlib import Path


class CommitUncertain(RuntimeError):
    """The database may have committed; do not delete the corresponding bytes."""


def connect(**kwargs):
    import psycopg
    from psycopg.rows import dict_row

    return psycopg.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"], connect_timeout=3,
        options="-c statement_timeout=5000", row_factory=dict_row, **kwargs,
    )


def migrate():
    migration = Path(__file__).parent / "migrations" / "001_create_files.sql"
    with connect(autocommit=True) as conn:
        conn.execute(migration.read_text(encoding="utf-8"))


class FileRepository:
    def insert(self, stored, owner_id, filename, purpose, media_type):
        with connect() as conn:
            conn.execute(
                """INSERT INTO files
                (file_id, owner_id, filename, purpose, media_type,
                 size_bytes, storage_path, sha256)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (stored.file_id, owner_id, filename, purpose, media_type,
                 stored.size_bytes, stored.storage_path, stored.sha256),
            )
            try:
                conn.commit()
            except Exception as exc:
                raise CommitUncertain() from exc

    def find_many(self, owner_id, file_ids):
        if not file_ids:
            return {}
        with connect() as conn:
            rows = conn.execute(
                """SELECT file_id, filename, purpose, media_type, size_bytes,
                          storage_path, status
                   FROM files
                   WHERE owner_id = %s AND file_id = ANY(%s) AND status = 'ready'""",
                (owner_id, list(file_ids)),
            ).fetchall()
        return {row["file_id"]: row for row in rows}


def schema_ready():
    with connect() as conn:
        conn.execute("SELECT file_id, owner_id, storage_path FROM files LIMIT 0")
    return True


if __name__ == "__main__":
    migrate()
