# Blood bank crossmatch workbench

A complete B5 full stack feature development task built on FastAPI, React
18, PostgreSQL 16, and Redis 7.2. The initial workspace is a blood unit
catalog with inventory analytics, a ward directory, and crossmatch
history. The feature work adds ABO and Rh compatibility gating with expiry
and irradiation checks, exclusive unit reservation holds that survive a
ten way concurrent race, a 48 hour hold window, idempotent issue with a
chain of custody ledger, and a React transfusion drawer that keeps the
catalog workflow intact.

The design centre is deterministic state verification. Fixtures come from
seed 519239, the service clock starts at a fixed epoch, and the verifier
drives only HTTP behaviour plus the frontend contract. That makes the same
suite pass on two different architectures: the reference implementation
enforces the exclusive hold with a database partial unique index inside a
write transaction (SQLite offline, PostgreSQL in the deployed stack),
while the alternative implementation guards dictionary state with a single
reentrant lock.

## Layout

The task.yaml and instruction.md files define the assignment.
The workspace directory holds the initial backend and frontend.
The solution directory holds solve.sh with reference.patch, plus
apply_alt_impl.sh with alt_impl.patch for the second valid implementation.
The verifier directory holds the behavior suite and run_verifier.sh.
The audit directory holds executed logs for the nop, reference,
alternative, and negative control runs, the clean environment package
list, the SPDX inventory, the compliance and static scans, and SHA256SUMS.
The tools directory holds the matrix runner, compliance scanner, static
checks, and the cross container live check. The docs directory holds
architecture notes on the state machine, invariant placement, and failure
behaviour.

## Run it

```bash
pip install -r workspace/backend/requirements.txt -r verifier/requirements.txt
bash solution/solve.sh
bash verifier/run_verifier.sh
cd workspace/frontend && npm ci && npm run build
```

For the container stack, docker compose up --build starts four services on
an internal backend network: db (PostgreSQL 16, schema.sql applied at
initialisation), cache (Redis 7.2), api (the built React bundle and the
API from one process, published on port 8000), and verify (the live check
from tools/live_check.py). The api connects to PostgreSQL through the
pg8000 1.31.2 driver and to Redis through redis-py 5.2.1, both installed
in the image from the root requirements.lock that the Dockerfile copies
and pip installs; catalog rows live in PostgreSQL and cached catalog
reads live in Redis under bb: keys. Running docker compose up --build
verify executes the cross container checks, including the live
reservation workflow with its refusals, exclusive hold, and idempotent
issue, and exits with the live check result. Against the initial
catalog only workspace the workflow routes do not exist, so verify exits
nonzero there by design. Without DATABASE_URL and REDIS_URL the
same code serves the deterministic embedded catalog with a process local
cache, which is the shape the offline verifier exercises.

## Evidence

Audit logs in this repository are captured from real runs in the authoring
sandbox. Docker was not available there, so no container build timing is
claimed and the compose stack itself was not started under Docker. The
deployed driver paths were exercised against real PostgreSQL and Redis
server processes running locally: tools/live_check.py failed against the
initial workspace and passed against both the reference and the
alternative api, each serving the catalog from PostgreSQL with Redis
caching while the workflow ran over HTTP. The React production build was
run locally with npm and Vite. The Playwright module runs against a
deployed stack when BB_E2E_URL is set and skips cleanly otherwise; the
live HTTP module behaves the same way with BB_API_URL. Regenerate the
evidence with python3 -B tools/run_matrix.py,
python3 -B tools/compliance_scan.py, and
python3 -B tools/static_checks.py, then verify hashes with
sha256sum -c audit/SHA256SUMS. Both scanners accept --out-dir for a read
only run against a temporary directory.
