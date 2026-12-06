"""Apply ordered SQL migrations transactionally to PostgreSQL."""

from pathlib import Path

from sqlalchemy import text

from app.db import get_engine


def migrate():
    directory = Path(__file__).resolve().parents[2] / "database" / "migrations"
    with get_engine().begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(7392041)"))
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_versions (version VARCHAR(100) PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        )
        applied = set(
            connection.execute(text("SELECT version FROM schema_versions")).scalars()
        )
        for file in sorted(directory.glob("[0-9]*.sql")):
            if file.name not in applied:
                # Migration SQL is trusted, repository-owned code, never request input.
                # These migrations contain plain DDL only (no procedural SQL or
                # semicolons inside literals). One statement per driver call.
                for statement in file.read_text().split(";"):
                    if statement.strip():
                        connection.exec_driver_sql(statement)
                connection.execute(
                    text("INSERT INTO schema_versions (version) VALUES (:version)"),
                    {"version": file.name},
                )
                print(f"Applied {file.name}")


if __name__ == "__main__":
    migrate()
