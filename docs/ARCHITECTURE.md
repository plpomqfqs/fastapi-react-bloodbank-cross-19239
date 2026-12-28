# Architecture notes

## State machine

A blood unit moves AVAILABLE to RESERVED on a successful reservation,
RESERVED to ISSUED on issue, and RESERVED back to AVAILABLE on release.
ISSUED is terminal for the bag. A reservation mirrors that path with
RESERVED, ISSUED, and RELEASED states. Every transition that touches the
physical bag appends a custody record, so the ledger alone can answer who
held the unit, who issued it, and under which idempotency key.

## Where the invariants live

Compatibility, expiry, and irradiation rules sit in one domain module with
no storage dependency. Both store architectures call the same gate, so the
clinical matrix cannot drift between implementations. The exclusive hold
invariant is the one place the architectures deliberately differ. The
reference store declares a partial unique index over active reservations
and writes inside BEGIN IMMEDIATE transactions, which is the same shape
schema.sql declares for PostgreSQL. The alternative store keeps
dictionaries behind one reentrant lock and performs each transition
atomically under that lock. The verifier cannot tell them apart, which is
exactly the property a behavior only suite should have.

## Failure behaviour

Refusals are typed and stable. Expired bags report 403 UNIT_EXPIRED before
any compatibility answer, incompatible groups and irradiation gaps report
422 with distinct codes, a held bag reports 409 UNIT_ALREADY_HELD, a closed
hold window reports 410 HOLD_EXPIRED, and a missing idempotency key
reports 400 IDEMPOTENCY_KEY_REQUIRED. The React drawer renders the message
and the code together, and its compatibility preview calls
GET /api/v1/compatibility as staff change the patient group, so most
refusals are visible before anyone clicks Reserve.

## Determinism

Fixtures derive from seed 519239 and the service clock starts at the
fixture epoch, so a test that pins the clock sees identical expiry and
hold behaviour on every machine. Reservation and custody identifiers are
random by design; tests assert on status, codes, counts, and ordering
rather than identifier values. The ten way race test releases all workers
from one barrier and asserts the exact outcome multiset of one 201 and
nine 409 responses.

## API surface

Catalog reads: GET /health, GET /api/v1/units with abo, rh, component, and
status filters, GET /api/v1/units/{id}, GET /api/v1/wards, and
GET /api/v1/crossmatches. Workflow reads: GET /api/v1/compatibility,
GET /api/v1/reservations with status and unit filters,
GET /api/v1/reservations/{id}, and GET /api/v1/custody. Workflow writes:
POST /api/v1/reservations, POST /api/v1/reservations/{id}/issue with an
Idempotency-Key header, and POST /api/v1/reservations/{id}/release.
