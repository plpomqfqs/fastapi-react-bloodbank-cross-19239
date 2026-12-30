"""PostgreSQL access for the deployed catalog stack.

When DATABASE_URL is configured the catalog rows live in PostgreSQL and
this module owns every statement that touches them, through the pg8000
driver. The schema in schema.sql is applied at startup and the synthetic
fixtures are inserted only into an empty catalog, so restarts against an
existing volume preserve stock movements instead of reseeding over them.
Each operation opens its own connection, which keeps the module safe to
call from the web framework thread pool without shared cursor state.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from clock import parse_iso
from seed_bloodbank import build_crossmatches, build_units, build_wards

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

UNIT_COLUMNS = (
    "id, abo, rh, component, irradiated, expires_at, status, shelf, volume_ml"
)


def parse_database_url(url: str) -> dict:
    """Split a postgresql:// URL into pg8000 connection arguments."""
    parts = urlsplit(url)
    if parts.scheme not in ("postgres", "postgresql"):
        raise ValueError("DATABASE_URL must use the postgresql scheme")
    return {
        "user": unquote(parts.username or "postgres"),
        "password": unquote(parts.password or ""),
        "host": parts.hostname or "localhost",
        "port": parts.port or 5432,
        "database": (parts.path or "/postgres").lstrip("/") or "postgres",
    }


@contextmanager
def connect(database_url: str):
    """Yield a pg8000 connection that commits on clean exit."""
    import pg8000.dbapi

    connection = pg8000.dbapi.connect(**parse_database_url(database_url))
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _statements(schema_text: str) -> list[str]:
    """Split schema.sql into single statements pg8000 can execute."""
    lines = [
        line for line in schema_text.splitlines() if not line.strip().startswith("--")
    ]
    return [chunk.strip() for chunk in "\n".join(lines).split(";") if chunk.strip()]


def _unit_row(row) -> dict:
    expires = row[5]
    if isinstance(expires, datetime):
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        expires = expires.astimezone(timezone.utc).isoformat()
    return {
        "id": row[0],
        "abo": row[1],
        "rh": row[2],
        "component": row[3],
        "irradiated": bool(row[4]),
        "expires_at": expires,
        "status": row[6],
        "shelf": row[7],
        "volume_ml": int(row[8]),
    }


def bootstrap(database_url: str, attempts: int = 15, delay: float = 1.0) -> dict:
    """Apply the schema and seed an empty catalog, retrying while PG boots."""
    last_error: Exception | None = None
    for _ in range(max(1, attempts)):
        try:
            with connect(database_url) as connection:
                cursor = connection.cursor()
                for statement in _statements(SCHEMA_PATH.read_text(encoding="utf-8")):
                    cursor.execute(statement)
                cursor.execute("SELECT COUNT(*) FROM blood_units")
                existing = int(cursor.fetchone()[0])
                if existing == 0:
                    _seed(cursor)
            return counts(database_url)
        except Exception as exc:  # database container still initialising
            last_error = exc
            time.sleep(delay)
    raise RuntimeError("PostgreSQL catalog unreachable at startup") from last_error


def _seed(cursor) -> None:
    for ward in build_wards():
        cursor.execute(
            "INSERT INTO wards (id, name, floor, specialty) VALUES (%s, %s, %s, %s)"
            " ON CONFLICT (id) DO NOTHING",
            (ward["id"], ward["name"], ward["floor"], ward["specialty"]),
        )
    for unit in build_units():
        cursor.execute(
            "INSERT INTO blood_units (" + UNIT_COLUMNS + ")"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (id) DO NOTHING",
            (
                unit["id"],
                unit["abo"],
                unit["rh"],
                unit["component"],
                unit["irradiated"],
                parse_iso(unit["expires_at"]),
                unit["status"],
                unit["shelf"],
                unit["volume_ml"],
            ),
        )
    for row in build_crossmatches():
        cursor.execute(
            "INSERT INTO crossmatches (id, unit_id, ward_id, result, recorded_at)"
            " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
            (
                row["id"],
                row["unit_id"],
                row["ward_id"],
                row["result"],
                parse_iso(row["recorded_at"]),
            ),
        )


def fetch_units(database_url: str) -> list[dict]:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT " + UNIT_COLUMNS + " FROM blood_units ORDER BY id")
        return [_unit_row(row) for row in cursor.fetchall()]


def fetch_unit(database_url: str, unit_id: str) -> dict | None:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT " + UNIT_COLUMNS + " FROM blood_units WHERE id = %s", (unit_id,)
        )
        row = cursor.fetchone()
        return _unit_row(row) if row else None


def fetch_wards(database_url: str) -> list[dict]:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT id, name, floor, specialty FROM wards ORDER BY id")
        return [
            {"id": row[0], "name": row[1], "floor": int(row[2]), "specialty": row[3]}
            for row in cursor.fetchall()
        ]


def fetch_crossmatches(database_url: str) -> list[dict]:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT id, unit_id, ward_id, result, recorded_at"
            " FROM crossmatches ORDER BY id"
        )
        rows = []
        for row in cursor.fetchall():
            recorded = row[4]
            if isinstance(recorded, datetime):
                if recorded.tzinfo is None:
                    recorded = recorded.replace(tzinfo=timezone.utc)
                recorded = recorded.astimezone(timezone.utc).isoformat()
            rows.append(
                {
                    "id": row[0],
                    "unit_id": row[1],
                    "ward_id": row[2],
                    "result": row[3],
                    "recorded_at": recorded,
                }
            )
        return rows


def update_unit_status(database_url: str, unit_id: str, status: str) -> None:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE blood_units SET status = %s WHERE id = %s", (status, unit_id)
        )


def counts(database_url: str) -> dict:
    with connect(database_url) as connection:
        cursor = connection.cursor()
        result = {}
        for table in ("blood_units", "wards", "crossmatches"):
            cursor.execute("SELECT COUNT(*) FROM " + table)
            result[table] = int(cursor.fetchone()[0])
        return result
