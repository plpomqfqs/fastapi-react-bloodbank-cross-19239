-- PostgreSQL 16 schema for the blood bank catalog stack.
-- Applied at database initialisation by docker compose and again at API
-- startup through db.py, so both paths converge on the same tables. The
-- catalog tables are seeded from the synthetic fixtures when empty. The
-- reservation and custody tables carry the stock movement ledger shape,
-- including the partial unique index that allows one active hold per bag.

CREATE TABLE IF NOT EXISTS wards (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    floor       INTEGER NOT NULL CHECK (floor >= 0),
    specialty   TEXT NOT NULL
);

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

CREATE INDEX IF NOT EXISTS blood_units_group_idx
    ON blood_units (abo, rh, component, status);

CREATE INDEX IF NOT EXISTS blood_units_expiry_idx
    ON blood_units (expires_at);

CREATE TABLE IF NOT EXISTS crossmatches (
    id          TEXT PRIMARY KEY,
    unit_id     TEXT NOT NULL REFERENCES blood_units (id),
    ward_id     TEXT NOT NULL REFERENCES wards (id),
    result      TEXT NOT NULL CHECK (result IN ('COMPATIBLE', 'INCOMPATIBLE')),
    recorded_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS crossmatches_unit_idx
    ON crossmatches (unit_id);

CREATE INDEX IF NOT EXISTS crossmatches_ward_idx
    ON crossmatches (ward_id);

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

CREATE UNIQUE INDEX IF NOT EXISTS one_active_hold_per_unit
    ON reservations (unit_id)
    WHERE status = 'RESERVED';

CREATE INDEX IF NOT EXISTS reservations_status_idx
    ON reservations (status);

CREATE TABLE IF NOT EXISTS custody_ledger (
    seq             BIGSERIAL,
    id              TEXT PRIMARY KEY,
    reservation_id  TEXT NOT NULL REFERENCES reservations (id),
    unit_id         TEXT NOT NULL REFERENCES blood_units (id),
    action          TEXT NOT NULL CHECK (action IN ('ISSUED', 'RELEASED')),
    actor           TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,
    recorded_at     TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS custody_reservation_idx
    ON custody_ledger (reservation_id);
