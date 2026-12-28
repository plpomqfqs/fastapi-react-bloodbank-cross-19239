-- PostgreSQL 16 schema for the deployed two container stack.
-- The offline verifier exercises the same invariants through the
-- deterministic local store, so this file is the production shape of the
-- data rather than a test fixture.

CREATE TABLE IF NOT EXISTS blood_units (
    id          TEXT PRIMARY KEY,
    abo         TEXT NOT NULL CHECK (abo IN ('O', 'A', 'B', 'AB')),
    rh          TEXT NOT NULL CHECK (rh IN ('+', '-')),
    component   TEXT NOT NULL CHECK (component IN ('RBC', 'PLASMA')),
    irradiated  BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at  TIMESTAMPTZ NOT NULL,
    status      TEXT NOT NULL DEFAULT 'AVAILABLE'
                CHECK (status IN ('AVAILABLE', 'RESERVED', 'ISSUED')),
    shelf       TEXT NOT NULL,
    volume_ml   INTEGER NOT NULL CHECK (volume_ml > 0)
);

CREATE TABLE IF NOT EXISTS reservations (
    id              TEXT PRIMARY KEY,
    unit_id         TEXT NOT NULL REFERENCES blood_units (id),
    ward_id         TEXT NOT NULL,
    patient_abo     TEXT NOT NULL CHECK (patient_abo IN ('O', 'A', 'B', 'AB')),
    patient_rh      TEXT NOT NULL CHECK (patient_rh IN ('+', '-')),
    requires_irradiated BOOLEAN NOT NULL DEFAULT FALSE,
    requested_by    TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'RESERVED'
                    CHECK (status IN ('RESERVED', 'ISSUED', 'RELEASED', 'EXPIRED')),
    created_at      TIMESTAMPTZ NOT NULL,
    hold_expires_at TIMESTAMPTZ NOT NULL
);

-- One active hold per physical bag, enforced by the database itself.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_hold_per_unit
    ON reservations (unit_id)
    WHERE status = 'RESERVED';

CREATE TABLE IF NOT EXISTS custody_ledger (
    id              TEXT PRIMARY KEY,
    reservation_id  TEXT NOT NULL REFERENCES reservations (id),
    unit_id         TEXT NOT NULL REFERENCES blood_units (id),
    action          TEXT NOT NULL CHECK (action IN ('ISSUED', 'RELEASED')),
    actor           TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,
    recorded_at     TIMESTAMPTZ NOT NULL
);
