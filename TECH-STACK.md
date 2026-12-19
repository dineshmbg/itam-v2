# Tech stack

Approved by the user on 2026-12-19. Change a layer here only after approval; update this file in the same commit.
Exact versions live in `portal/requirements.txt`, `deploy/requirements-container.txt` and `portal/frontend/package-lock.json`.

| Layer | Choice | Version | Why it fits this project |
|---|---|---|---|
| Frontend | Plain JavaScript + CSS, Chart.js | Chart.js 4.5.1 | Already built to the approved design (`DESIGN.md`); every font and library is stored locally, no CDN |
| Backend | Python, Starlette, Uvicorn | Python 3.14, Starlette 1.10.0, Uvicorn 0.35.0 | Shares its rules with the Excel import tools (`tools/`), which are also Python |
| Runtime and hosting | Production: one Podman container on the Ubuntu VM. Dev PC: Windows Scheduled Task | Image: Python 3.14.11 on Debian trixie, fixed by digest | Runs on the existing server, office LAN only, no internet at run time |
| Primary database | PostgreSQL, installed directly on the Windows server (not in a container) | 18 (dev PC: 18.7) | See below |
| Other data stores | None | - | PostgreSQL also does search (`pg_trgm`) and live updates (`LISTEN/NOTIFY`) |
| Database access | Direct SQL through psycopg, no ORM | 3.3.6 | Report-heavy queries; schema changes are repeatable statements run by `portal/db/setup.py` |
| Sign-in | Built-in accounts and sessions (scrypt), optional 2FA, optional domain login | ldap3 2.9.1 | Works offline |
| JSON output | Python's own `json` | standard library | Replaced `orjson` on 2026-12-19, see "Package decisions" |
| Build and tests | esbuild, npm, pytest | 0.28.2, Node 26, 8.4.2 | Builds and tests run offline from stored packages |

## Why PostgreSQL

- **Data:** assets, calls, engineers, PM and repair jobs all refer to each other (58 tables and 23 views on 2026-12-19).
- **Transactions:** an edit and its audit record must be saved together.
- **Main screens:** asset search, call register, dashboards, PM cycles, quarterly and Excel/PDF reports.
- **Size:** the dev copy was 182 MB on 2026-12-19, largest table about 41,000 rows. One server is enough.
- **Operations:** daily backups, a second copy, and a restore drill (`portal/db/restore_drill.py`).

## Rejected

- **React + TypeScript with a Node.js backend:** rewrites working screens and import rules with no proven gain for users.
- **SQLite:** one writer at a time, while engineers, imports and scheduled jobs all write to the same data.

## Package decisions (2026-12-19)

- **Starlette 0.47.3 to 1.10.0, Pillow 12.3.0 to 13.0.0, pyasn1 0.6.1 to 0.6.5:** published security flaws in the old versions.
  Starlette 1.11.x was one day old, so the eight-week-old 1.10.0 was chosen.
- **orjson removed:** it has a published memory flaw when writing nested lists (PYSEC-2026-4406) with no fixed release, and the
  portal only used it for writing JSON.
- The dev PC installs from `portal/vendor/wheels`; the container has its own list that also pins indirect packages and pandas.

## Known limits and growth path

- The database does not record a schema version; `setup.py` re-applies every change safely instead.
- Only 14 foreign keys exist, so the portal code protects most links between tables.
- Domain login has not been proven against the real domain controller.
- The production PostgreSQL and Podman versions have not been checked from the dev PC.
- PostgreSQL 18 is supported until November 2030. If load grows, raise `PORTAL_POOL_MAX` and look at slow queries before adding any second data store.
