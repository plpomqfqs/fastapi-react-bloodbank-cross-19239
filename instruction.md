# Blood bank crossmatch reservations

You are extending a hospital blood bank inventory catalog. The initial
workspace serves a read only catalog of synthetic blood units, wards, and
historical crossmatch rows through FastAPI, with a React catalog page on
top. Transfusion staff need the working half of the product: reserve a
specific bag for a patient, issue it inside a hold window, or release it
back to stock, with every movement written to a chain of custody ledger.

All data is synthetic and seeded with seed 519239. The fixture epoch is
2027-01-04T08:00:00Z, and the service clock starts there so expiry and hold
behaviour reproduce on any machine. Unit U-0001 is a rare irradiated
O negative red cell unit, U-0004 is already expired, and U-0003 is
AB positive plasma. There are 96 units, 12 wards, and 80 crossmatch rows.

## What to build

Keep every catalog route working exactly as it does now, then add the
reservation workflow to the API and the React workbench.

### Reservation rules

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

### Exclusive holds

A physical bag can carry only one active hold. A second reservation for a
held unit returns 409 with code UNIT_ALREADY_HELD, and ten concurrent
requests for the same rare unit must produce exactly one 201 and nine 409
responses with no double reserved bag. Enforce this where races cannot
slip through, for example with a database partial unique index inside a
write transaction, or with a lock that covers the whole state transition.

### Issue, release, and custody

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

### React workbench

Selecting a catalog row opens a reservation drawer. Staff pick the patient
blood group, ward, requester, and irradiation requirement, then reserve,
issue, or release from the drawer. Server refusals and successes surface
in an alert region, the catalog refreshes after each action, and the chain
of custody ledger renders below the catalog. The group filter and catalog
table from the initial workspace keep working.

## Verification

Install the pinned backend and verifier dependencies, then run the suite:

```bash
pip install -r workspace/backend/requirements.txt -r verifier/requirements.txt
bash verifier/run_verifier.sh
```

The verifier is behavior only. It drives the HTTP API and reads the
frontend contract, so any architecture that honours the rules above
passes, while skipped compatibility checks, unlocked holds, or missing
idempotency fail. A Playwright module covers the deployed browser flow
when BB_E2E_URL points at a running stack.
