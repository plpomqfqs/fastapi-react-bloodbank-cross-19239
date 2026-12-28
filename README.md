# Blood bank crossmatch workbench

A complete B5 full stack feature development task built on FastAPI, React
18, and a PostgreSQL 16 schema. The initial workspace is a read only blood
unit catalog. The feature work adds ABO and Rh compatibility gating with
expiry and irradiation checks, exclusive unit reservation holds that
survive a ten way concurrent race, a 48 hour hold window, idempotent issue
with a chain of custody ledger, and a React transfusion drawer that keeps
the catalog workflow intact.

The design centre is deterministic state verification. Fixtures come from
seed 519239, the service clock starts at a fixed epoch, and the verifier
drives only HTTP behaviour plus the frontend contract. That makes the same
suite pass on two different architectures: the reference implementation
enforces the exclusive hold with a database partial unique index inside a
write transaction, while the alternative implementation guards dictionary
state with a single reentrant lock.

## Layout

The task.yaml and instruction.md files define the assignment.
The workspace directory holds the initial backend and frontend.
The solution directory holds solve.sh with reference.patch, plus a second
valid implementation under solution/alt_impl.
The verifier directory holds the behavior suite and run_verifier.sh.
The audit directory holds executed logs for the nop, reference,
alternative, and negative control runs, the clean environment package
list, the SPDX inventory, the compliance scan, and SHA256SUMS.
The tools directory holds the matrix runner and compliance scanner that
regenerate the audit evidence. The docs directory holds architecture
notes on the state machine, invariant placement, and failure behaviour.

## Run it

```bash
pip install -r workspace/backend/requirements.txt -r verifier/requirements.txt
bash solution/solve.sh
bash verifier/run_verifier.sh
cd workspace/frontend && npm ci && npm run build
```

For the container stack, docker compose up --build starts the app on port
8000 beside PostgreSQL 16 with schema.sql applied at database init. The
application serves the built React bundle and the API from one process.
The embedded deterministic store is what the offline verifier exercises;
the compose database carries the production schema shape, including the
partial unique index that mirrors the reference hold invariant.

## Evidence

Audit logs in this repository are captured from real runs in the authoring
sandbox, where Docker was not available, so no container build timing is
claimed. The React production build was run locally with npm and Vite.
The Playwright module runs against a deployed stack when BB_E2E_URL is set
and skips cleanly otherwise; offline UI coverage comes from the contract
tests. The verifier needs only pytest beyond the backend requirements:
it drives the ASGI application through a pure standard library caller
in verifier/conftest.py, and audit/clean_environment.txt records the
exact package set of the clean virtual environment the matrix ran in,
with zero MPL transitive HTTP packages present. Regenerate everything
with python3 tools/run_matrix.py and
python3 tools/compliance_scan.py, then verify hashes with
sha256sum -c audit/SHA256SUMS.
