# Blood bank crossmatch reservations

You are extending a hospital blood bank inventory catalog. The initial
workspace serves a catalog of synthetic blood units, wards, and historical
crossmatch rows through FastAPI, with a React workbench on top. Transfusion
staff need the working half of the product: reserve a specific bag for a
patient, issue it inside a hold window, or release it back to stock, with
every movement written to a chain of custody ledger.

All data is synthetic and seeded with seed 519239. The fixture epoch is
2027-01-04T08:00:00Z, and the service clock starts there so expiry and hold
behaviour reproduce on any machine. Unit U-0001 is a rare irradiated
O negative red cell unit, U-0004 is already expired, and U-0003 is
AB positive plasma. There are 96 units, 12 wards, and 80 crossmatch rows.

## Runtime stack

The root requirements.lock pins FastAPI, Uvicorn, and Pydantic plus the
real service drivers pg8000 1.31.2 for PostgreSQL and redis-py 5.2.1 for
Redis, with every transitive package pinned as well, and the Dockerfile
copies that lock file and installs it with pip so both drivers are present
in the api and verify image. workspace/backend/requirements.txt carries
the same pins for offline runs. When DATABASE_URL is set, catalog rows
live in PostgreSQL through pg8000 and schema.sql is applied and seeded at
startup. When REDIS_URL is set, catalog list and inventory summary reads
are cached in Redis under bb: keys with a short time to live. Without
those variables the same routes run on the deterministic embedded catalog
and a process local cache, which is how the offline verifier exercises the
service. GET /health returns the minimal status payload and
GET /health/ready reports the active database and cache modes with live
probe results.

The compose stack runs four services on an internal backend network. The
db service is PostgreSQL 16 with schema.sql applied at initialisation, the
cache service is Redis 7.2, the api service builds from the Dockerfile and
waits for both to report healthy, and the verify service runs
tools/live_check.py from the same image, talking to api over HTTP,
confirming the catalog through direct PostgreSQL and Redis connections,
and driving the reservation workflow end to end with expiry and
compatibility refusals, an exclusive hold, a conflicting second hold, and
an idempotent issue. That workflow does not exist in the initial
workspace, so the verify service exits nonzero against the unmodified
stack and passes only once the workflow below is implemented.
Catalog reads include GET /api/v1/units with group, component, status,
shelf, irradiation, and search filters plus sorting and pagination,
GET /api/v1/units/{id}, GET /api/v1/wards and GET /api/v1/wards/{id},
GET /api/v1/crossmatches, and statistics at /api/v1/stats/inventory,
/api/v1/stats/expiry, and /api/v1/stats/crossmatches. Keep every catalog
route working exactly as it does now, then add the reservation workflow
to the API and the React workbench. Unit status changes from the workflow
must be visible in catalog reads, and cached catalog payloads must not
serve stale stock after a movement.

## Reservation rules

POST /api/v1/reservations accepts unit_id, ward_id, patient_abo,
patient_rh, requires_irradiated, and requested_by. On success it returns
201 with the reservation, whose hold_expires_at is exactly 48 hours after
creation.

Compatibility is enforced on the server:

1. Red cells follow donor antigen containment. O red cells may go to any
   ABO group, A to A or AB, B to B or AB, and AB only to AB. An Rh
   positive red cell unit must never be reserved for an Rh negative
   patient. Violations return 422 with code INCOMPATIBLE_GROUP.
2. Plasma inverts the ABO direction because donor antibodies carry the
   risk. AB plasma may go to any group, A plasma to A or O, B plasma to
   B or O, and O plasma only to O. Rh typing does not gate plasma.
3. An expired unit returns 403 with code UNIT_EXPIRED, and this check
   wins over compatibility so staff see the disposal reason first.
4. When requires_irradiated is true and the unit is not irradiated, the
   request returns 422 with code IRRADIATION_REQUIRED.
5. An unknown unit returns 404. Invalid patient groups fail request
   validation with 422.

## Exclusive holds

A physical bag can carry only one active hold. A second reservation for a
held unit returns 409 with code UNIT_ALREADY_HELD, and ten concurrent
requests for the same rare unit must produce exactly one 201 and nine 409
responses with no double reserved bag. Enforce this where races cannot
slip through, for example with a database partial unique index inside a
write transaction, or with a lock that covers the whole state transition.

## Issue, release, and custody

POST /api/v1/reservations/{id}/issue requires an Idempotency-Key header;
without one it returns 400 with code IDEMPOTENCY_KEY_REQUIRED. The first
issue returns 201, moves the reservation and unit to ISSUED, and appends
one custody record. Replaying the same key returns 200 with the original
custody record and writes nothing new. Issuing again under a different
key returns 409. Issuing after the 48 hour hold window returns 410 with
code HOLD_EXPIRED.

POST /api/v1/reservations/{id}/release returns an active hold to stock:
the unit becomes AVAILABLE again, the reservation becomes RELEASED, and a
custody record is appended. Releasing a reservation that is not an active
hold returns 409.

GET /api/v1/reservations/{id} returns one reservation,
GET /api/v1/reservations lists reservations with status and unit filters,
and GET /api/v1/custody lists the ledger in recorded order.
GET /api/v1/compatibility previews a unit against a patient group without
reserving it, returning compatible plus a reasons list drawn from the same
error codes, so the drawer can warn staff before they commit.

## React workbench

Selecting a catalog row opens a reservation drawer. Staff pick the patient
blood group, ward, requester, and irradiation requirement, then reserve,
issue, or release from the drawer. Server refusals and successes surface
in an alert region, the catalog refreshes after each action, and the chain
of custody ledger renders below the catalog. The group filter, inventory
summary, ward directory, and catalog table from the initial workspace keep
working.

## Verification

Install the pinned backend and verifier dependencies, then run the suite:

```bash
pip install -r workspace/backend/requirements.txt -r verifier/requirements.txt
bash verifier/run_verifier.sh
```

The verifier is behavior only. It drives the HTTP API and reads the
frontend contract, so any architecture that honours the rules above
passes, while skipped compatibility checks, unlocked holds, or missing
idempotency fail. Against a deployed stack, set BB_API_URL to the api
origin to run the live HTTP module, and BB_E2E_URL plus a Playwright
Chromium install to run the browser flow. The compose verify service
covers the cross container catalog, database, and cache checks plus the
live reservation workflow, and fails on the initial workspace.
