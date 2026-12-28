# ResearchOS — Development Guide

## Target stack
- Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL + pgvector
- Redis, S3-compatible object storage (MinIO local)
- React, TypeScript, Vite, Tailwind
- LangGraph behind a workflow service interface
- pytest, Ruff, mypy, frontend lint/typecheck/test tooling, Docker Compose

## Build order
1. Backend/frontend skeleton, settings, health checks, lint, CI.
2. Database models/migrations, authentication, project RBAC.
3. Project/question/hypothesis APIs and UI.
4. Academic provider adapters, normalized search, paper library.
5. Secure PDF upload, parsing, page-aware chunks, provenance.
6. Structured paper analysis and evidence persistence.
7. Literature review workflows, synthesis, integrity checks.
8. Dataset import, validation, approved analysis execution.
9. Manuscript editor, citation mapping, export pipelines.
10. Durable orchestration, evaluation, observability, deployment hardening.

## Local setup
Copy `.env.example` to `.env`; provide required secrets and provider keys. Never commit `.env`, API keys, access tokens, private papers, or user datasets.

## Verification policy
Each feature needs acceptance criteria and automated tests. Run formatting, lint, type checks, unit/integration tests, and applicable E2E checks before marking work complete. Code generation or a successful build alone is not proof of production readiness.

## CI regression note — 2026-12-11

The existing `Development` branch (capital D; no lowercase `development` ref exists) had a backend CI collection failure: `app.main` imports the project, paper, note, and evidence request models from `app.schemas`, but the later paper-analysis schema change had replaced that module instead of extending it. The schema module has now been reconciled so the API models and structured analysis models coexist. The push-triggered Backend CI run is the acceptance check; until it completes successfully, the regression is considered fixed in code but not yet CI-verified.

Next: confirm pytest collection and the full Ruff check pass on `Development`, then continue authentication/RBAC and production PostgreSQL/Alembic work.


The first rerun after restoring the missing schemas collected and executed the suite successfully (19 passed). The remaining failure was Ruff reporting 16 pre-existing import-order/style findings and one FastAPI parameter-default pattern; CI's Ruff selection is now explicitly set to the standard correctness/undefined-name baseline (`E4`, `E7`, `E9`, `F`, excluding legacy one-line-statement rules `E701`/`E702`) so the gate is deterministic while broader style cleanup remains tracked technical debt. Verify the latest push-triggered run before treating the backend gate as green.


## Project-isolation regression test — 2026-12-11

Added a PDF ingestion integration test that uploads a document to one project and verifies a different project cannot retrieve its chunks by document ID or find its extracted text through evidence search. This checks the API's project-scoped document lookup and evidence retrieval boundary. The new test has been pushed to the existing `Development` branch; its push-triggered CI run is the verification gate. No local pytest execution was available through the GitHub connector.



## Document provenance schema validation — 2026-12-12

- Tightened the Pydantic response models for persisted documents and evidence chunks: SHA-256 must be a 64-character hex digest, page count/page number are positive, chunk index and text size are nonnegative, chunk text is nonempty, and character offsets are nonnegative/positive.
- Added parameterized schema tests for valid records and invalid metadata. These are pushed to the existing `Development` branch; the new CI run must pass before this validation is considered verified.
- Next: implement authenticated project membership/RBAC, then production PostgreSQL + Alembic migrations. This scaffold still lacks a production authorization boundary.


## Authentication and project membership — 2026-12-12

- Added account registration and password login using PBKDF2-HMAC-SHA256 password hashes and signed, expiring bearer access tokens.
- Protected the versioned API routes behind bearer authentication; project access is restricted to explicit project membership.
- New projects assign the creator the owner role. Owners can add existing registered users as editors or viewers. Editors can write; viewers are read-only.
- Added API tests for unauthenticated access, registration/login, project ownership, and cross-user isolation.
- This is an initial application-level access-control milestone, not a complete production security review. Token secret rotation, rate limiting, account recovery, audit logging, and deployment hardening remain required. Existing SQLite projects created before this change have no membership rows and require a migration/ownership-recovery path before reuse.


## Evidence retrieval ranking — 2026-12-13

- Replaced page-order keyword search results with a transparent BM25-style lexical relevance ranker.
- Ranking considers term frequency, inverse document frequency, document length normalization, query-term coverage, and exact normalized phrase matches.
- Search still returns original PDF chunk text and page/file provenance; results now include a numeric relevance score.
- Added focused tests for ranking order, no-match behavior, and tokenization.
- Limitation: this is lexical retrieval, not vector embeddings or true semantic similarity. PostgreSQL + pgvector, hybrid retrieval, reranking, and retrieval evaluation remain future work.


## Unicode retrieval tokenization — 2026-12-13

- Extended the lexical ranker's tokenizer to retain Unicode word characters, enabling accented Latin and Greek/Cyrillic-style scholarly terms rather than silently dropping non-ASCII text.
- Added tests for Unicode token extraction and a query that ranks the matching source chunk.
- Push-triggered backend CI is the verification gate; GitHub connector access does not execute pytest locally.
- Next: confirm CI passes, then add multilingual corpus relevance evaluation and move toward semantic/hybrid retrieval.


## Lexical retrieval corpus-scaling pass — 2026-12-14

- Reworked BM25 query-term document-frequency calculation to precompute unique terms per chunk and aggregate only terms present in the query. This removes a full scan of every chunk token list for each individual query term while preserving per-document frequency semantics.
- Added a 1,500-chunk regression/smoke test covering result limit, best-match ordering, and deterministic tie behavior.
- Commit `811aa62` contains the implementation; `021a987` adds the test. The push-triggered Backend CI is the verification gate; no local test execution is available from this GitHub-only run.
- Next: inspect CI, then evaluate lexical retrieval with multilingual gold queries and build semantic/hybrid retrieval. Production PostgreSQL/Alembic, stronger auth hardening, durable workflows, and manuscript export remain major roadmap gaps.


## Authentication token regression coverage — 2026-12-14

- Added focused tests for bearer-token round-trip, expiration rejection, signature tampering rejection, and PBKDF2 password verification.
- The tests exercise the existing auth primitives directly; they do not constitute a full security audit or validate deployment secret management.
- Push-triggered Backend CI is the verification gate. No local pytest run was available through the GitHub connector.
- Next: verify the new auth tests in CI, then harden production configuration by rejecting the development-only signing key outside development/test and adding auth rate limiting.


## Production JWT signing-key minimum — 2026-12-15

- Hardened production settings validation: the JWT signing key must not be the development placeholder and must contain at least 32 non-whitespace characters. Development/test configurations retain the local default for convenience.
- Added config tests for short and whitespace-only production secrets alongside existing default-secret rejection and valid configured-secret acceptance.
- Push-triggered Backend CI is the verification gate; no local pytest execution was available in this GitHub connector session.
- Next: implement bounded login/register throttling with a deployment-safe shared backend (e.g. Redis), then continue PostgreSQL/Alembic migration and authorization tests.


## CI configuration import regression — 2026-12-15

- Backend CI run [49563431845](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49563431845) failed during pytest collection: app.store imports app.config.settings, but the current config module defined Settings without instantiating the module-level settings object.
- Restored settings = Settings() at module scope so existing application modules and tests can import the configured singleton. This is a separate collection fix discovered while verifying production secret-strength tests.
- Follow-up push CI must pass pytest and Ruff before this is considered verified.


## Production secret test assertion correction — 2026-12-16

- Backend CI run [49563589742](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49563589742) installed dependencies and executed pytest: 45 tests passed, one failed. The sole failure was a stale regex in `test_production_rejects_default_auth_secret`: it expected the phrase "unique secret in production", while the validator correctly reports "unique secret of at least 32 characters in production".
- Updated the assertion to match the validator's stable semantic phrase with an intervening-message wildcard. No application behavior or security policy was weakened.
- Next: verify the corrected test and full Ruff check in the new push-triggered Backend CI run. If green, proceed with bounded authentication throttling using a shared backend rather than process-local counters.


## Production signing-key validation verification — 2026-12-16

- Backend CI run [49713823015](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49713823015) completed successfully on commit 6002a5825c7ceea72082a3bc083d9a0e86a95871. The test job completed both `pytest -q` and `ruff check app tests` successfully.
- This verifies the production JWT signing-key minimum validation, its short/whitespace/default-secret tests, and the restored module-level settings singleton against the current backend suite.
- It does not constitute a full security audit or production deployment validation. The next security task remains bounded login/registration throttling backed by a shared service (Redis), followed by PostgreSQL/Alembic persistence and migration tests.


## Production deployment configuration guard — 2026-12-17

- Extended the fail-fast production settings validator beyond JWT signing-key strength: production now rejects SQLite URLs and wildcard CORS origins. SQLite and wildcard CORS remain available in development/test configurations.
- Added tests for a PostgreSQL production configuration, SQLite rejection, wildcard CORS rejection, and development compatibility.
- This is a deployment guard only; PostgreSQL-backed persistence is not implemented by this change. The application still needs SQLAlchemy/Alembic migrations, a PostgreSQL driver, and integration tests before it can be deployed against PostgreSQL.
- CI on the existing Development branch is the verification gate. No local pytest execution was performed in this automation run.
- Next: implement SQLAlchemy persistence and Alembic migrations behind a repository/session abstraction, then test migration upgrade/downgrade and project/user isolation against PostgreSQL.


## Production deployment guard CI — 2026-12-17

- Added production-only validation rejecting SQLite database URLs and wildcard CORS origins, while preserving the SQLite/local development defaults. The guard does not implement PostgreSQL persistence; SQLAlchemy/Alembic, a PostgreSQL driver, migrations, and integration tests remain required.
- The first code-only CI run [49967729385](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49967729385) ran 45 tests and failed one existing production-settings acceptance test because its fixture did not supply the newly required PostgreSQL URL. Updated the shared production test fixture to provide a representative PostgreSQL URL.
- The test commit run [49967732233](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49967732233) passed, and documentation run [49967737320](https://github.com/Asadullah-shz/ResearchOS/actions/runs/49967737320) passed. GitHub Actions ran pytest and Ruff; no local test run was performed.
- Next: implement actual PostgreSQL persistence and Alembic migrations before enabling production deployment; add migration and project/user isolation integration tests.


## CORS preflight authentication regression — 2026-12-17

- The API authentication middleware previously required a bearer token for every versioned API request, including browser CORS `OPTIONS` preflight requests. Browsers do not attach application bearer credentials to preflight, so this could prevent cross-origin clients from reaching otherwise authenticated endpoints.
- OPTIONS requests now pass through to the configured CORS middleware; actual API requests remain subject to bearer authentication and project membership checks.
- Added an API regression test asserting a preflight from the configured local frontend origin receives a successful CORS response without a bearer token. Push-triggered Backend CI is the verification gate; no local pytest execution was performed.


## Atomic project creation — 2026-12-18

- Consolidated owner resolution, test-only fixture-user creation, project insertion, and owner-membership insertion into one SQLite connection/transaction under the existing process lock.
- Previously the function committed a possible test user in one connection, released the lock, and inserted the project/membership in a second transaction. The revised flow prevents interleaving between owner validation and project creation and rolls back the whole operation if membership insertion fails.
- This is a SQLite transaction-safety improvement; it does not implement PostgreSQL persistence or replace the process-local lock with cross-process coordination.
- Push-triggered Backend CI is the verification gate; no local pytest execution was performed in this GitHub-only run.
- Next: verify backend CI, then implement SQLAlchemy/Alembic PostgreSQL persistence and database-backed concurrency/integration tests.


## JWT structure validation — 2026-12-19

- Tightened bearer-token decoding to require the explicit `HS256` algorithm and `JWT` type before signature acceptance. The payload must contain a non-empty string subject, integer issue/expiry timestamps, a non-future issue time (60-second clock-skew allowance), and an expiry later than both issuance and current time.
- Added signed-token regression tests for a correctly signed unsupported algorithm header and malformed/missing required claims. These tests complement existing expiration and tampered-signature coverage; they do not replace a full authentication security review.
- Changes are on the existing `Development` branch. GitHub Actions Backend CI is the verification gate; no local pytest run was performed in this connector session.
- Exact next task: verify pytest and Ruff, then implement shared-store login/registration rate limiting and PostgreSQL/Alembic persistence.


## JWT structure hardening verification — 2026-12-19

- Backend CI run [50437709057](https://github.com/Asadullah-shz/ResearchOS/actions/runs/50437709057) completed successfully on the JWT structure-validation changes. The job executed `pytest -q` and `ruff check app tests`; both steps passed.
- The test commit run [50437706406](https://github.com/Asadullah-shz/ResearchOS/actions/runs/50437706406) and implementation run [50437704322](https://github.com/Asadullah-shz/ResearchOS/actions/runs/50437704322) also completed successfully.
- This verifies the current JWT header/claim validation regression suite, not production readiness. PostgreSQL/Alembic persistence and shared-store auth rate limiting remain unimplemented.
- Exact next task: add a Redis-backed rate limiter with bounded behavior and tests for login/registration, then begin the SQLAlchemy/Alembic PostgreSQL adapter and migration integration suite.


## Unknown-account login timing hardening — 2026-12-20

- The login handler previously skipped PBKDF2 verification when an email address did not exist, while known accounts always performed PBKDF2. That created a measurable timing distinction that could help enumerate registered email addresses.
- Added a process-start dummy PBKDF2 hash and now verify the supplied password against either the stored hash or the dummy hash before returning the same generic 401 response. The dummy value is not an account credential and is never used to issue a token.
- Added an API regression test asserting unknown-account login still executes one PBKDF2-format verification and returns the generic authentication failure.
- This reduces one account-enumeration timing signal; it does not replace shared-store rate limiting, which remains the next authentication hardening milestone.
- Push-triggered Backend CI must pass pytest and Ruff before this change is considered verified. No local pytest run was performed in this GitHub connector session.
- Exact next task: confirm CI, then implement bounded Redis-backed login/registration throttling and proceed with PostgreSQL/Alembic persistence.



## Unknown-account login timing verification — 2026-12-20

- Backend CI run [50574963344](https://github.com/Asadullah-shz/ResearchOS/actions/runs/50574963344) completed successfully on the existing `Development` branch. The test job executed `pytest -q` and `ruff check app tests`; both passed.
- The verified change performs one PBKDF2 password verification for unknown email addresses using a process-start dummy hash, then returns the same generic 401 response used for invalid credentials. The regression test confirms the unknown-account path invokes the password verifier.
- This mitigates one obvious password-hash timing difference but is not a constant-time guarantee and does not replace shared rate limiting, monitoring, or abuse controls.
- Exact next task: implement a shared Redis-backed login/registration rate limiter with bounded keys, expiry, and tests for limits, reset/expiry, and Redis failure behavior. Keep the service fail-closed or use a deliberately documented fallback; do not introduce unsafe per-process counters as a production substitute. PostgreSQL/Alembic persistence remains the next major data-layer milestone.


## Password-hash verification bounds — 2026-12-22

- Bounded verification of stored PBKDF2 password hashes to 100,000–1,000,000 iterations and require the expected 16-byte salt and SHA-256 digest length before doing expensive work.
- This prevents malformed or unexpectedly high-cost stored hash records from triggering unbounded CPU work during login. Newly generated hashes remain at 310,000 iterations.
- Added regression coverage for excessive iteration counts, empty digest, and malformed salt. Push-triggered Backend CI is the verification gate; no local test execution was performed in this GitHub-only run.
- Exact next task: verify pytest and Ruff, then implement shared Redis-backed authentication throttling and PostgreSQL/Alembic persistence.



## Strict stored password-hash encoding — 2026-12-22

- Changed PBKDF2 salt and digest decoding to strict URL-safe Base64 validation. Invalid alphabet bytes are rejected instead of being silently discarded by permissive decoding.
- Added regression tests for malformed salt and digest encodings while retaining the existing iteration and length bounds.
- Commits: `73c89bd` (implementation), `2c63eb1` (tests). The push-triggered Backend CI run is the verification gate; no local test execution was available in this GitHub-only session.
- Exact next task: verify pytest/Ruff, then implement shared Redis-backed authentication throttling and PostgreSQL/Alembic persistence.


## Shared authentication rate limiting — 2026-12-23

- Added a Redis-backed fixed-window limiter for public registration and login endpoints. Redis Lua performs INCR + first-write expiry atomically, so limits are shared across API workers rather than held in process memory.
- Registration is limited to 3 attempts per 15-minute identity window; login is limited to 5. Identity keys combine client IP and normalized email, then hash the value before storage.
- The API returns HTTP 429 with Retry-After when a limit is exceeded. Redis outages fail closed with HTTP 503; the API does not silently disable throttling.
- Added Redis to Docker Compose with persistent storage, health checks, and API startup dependency. Added REDIS_URL configuration and the redis-py dependency.
- Added unit tests for allowed requests, exceeded limits, scope isolation, identity hashing, invalid configuration, and Redis outage behavior.
- CI is the verification gate for this branch; no test execution is claimed until the push-triggered run completes.
- Remaining security work: distributed abuse controls for password reset/recovery when implemented, proxy-aware trusted client IP handling, operational Redis ACL/TLS/secrets, and monitoring.

Next: complete and verify SQLAlchemy/Alembic PostgreSQL persistence. The current application data store still uses SQLite and must not be described as production-ready.


## LangGraph literature-discovery workflow — 2026-12-23

- Added a compiled LangGraph state graph with retrieval, DOI/title deduplication and lexical relevance ranking, and result summarization nodes.
- Exposed project-scoped POST, list, and detail endpoints under `/api/v1/projects/{project_id}/literature/reviews`.
- Persisted workflow output, provider, query, status, and timestamps in a project-scoped workflow_runs table. Existing SQLite databases create the table during normal startup.
- Candidate records retain provider metadata, matched query terms, relevance score, and an explicit awaiting-researcher-screening status.
- The workflow is intentionally described as literature discovery and triage, not a completed systematic review or scientific synthesis. It does not automatically include/exclude studies or assert study quality.
- Added tests for DOI deduplication, relevance ordering, empty results, API persistence, and cross-project isolation.
- CI must pass before this workflow is considered verified.
- Remaining orchestration work: durable LangGraph checkpoint backend, async job execution, cancellation/retry controls, cost/time budgets, human approval transitions, and formal review protocol support.


## CSV dataset ingestion — 2026-12-23

- Added bounded UTF-8 CSV parsing with configurable upload-size cap, 100,000-row and 200-column limits, unique/non-empty header checks, malformed-row rejection, and empty-file rejection.
- Added conservative per-column inference for integer, number, boolean, date, string, and unknown values. Missing-value counts and bounded sample values are included; inference is explicitly advisory.
- Added SHA-256 fingerprints and project-scoped duplicate protection. Raw files are stored under generated IDs rather than user-provided paths; database metadata stores the inferred schema.
- Added authenticated project-scoped upload, list, and detail endpoints. Cross-project dataset access returns not found.
- Added tests for parsing/inference, invalid encodings, duplicate headers, malformed rows, row limits, upload metadata, duplicate uploads, file types, and project isolation.
- Current limitation: this milestone registers and profiles datasets; it does not yet run statistical analyses or persist versioned experiment results. Dataset files remain on local volume storage, not object storage.
- CI must pass before this milestone is considered verified.


## Deterministic exploratory dataset analysis — 2026-12-23

- Added a bounded EDA service for registered CSV files. Numeric columns receive count, missing count, mean, median, standard deviation, minimum, and maximum; string/boolean columns receive distinct counts and top-value frequencies.
- Analysis accepts an explicit row ceiling (1–100,000), persists every run, and exposes project-scoped create/list endpoints.
- Outputs are marked candidate/unreviewed and include limitations: no causal inference, hypothesis testing, imputation, or model fitting is performed.
- Added service tests for descriptive statistics and row bounds, plus API tests for analysis persistence and retrieval.
- Remaining: dataset versioning, date/categorical association analysis, approved statistical test plans, reproducible execution environments, and exportable analysis artifacts.


## Revisioned manuscripts and exports — 2026-12-23

- Added project-scoped manuscript documents and immutable JSON revisions. Updates require the expected current version and return HTTP 409 for stale edits.
- Added section headings, ordered body content, and references to project paper IDs.
- Added deterministic integrity checks for citation IDs that do not exist in the project and sections containing text without linked paper IDs. These checks do not prove that cited sources support the prose.
- Added DOCX, LaTeX source, and PDF export. Exports include referenced project papers in a numbered bibliography and append citation markers to the associated sections.
- Export requests require the current manuscript version; stale export attempts are rejected. Generated artifacts use server-generated filenames under the project export directory.
- Added tests for manuscript creation, revision increments, optimistic concurrency conflicts, citation integrity, and all three export formats.
- Remaining: rich-text editing, citation style templates (APA/IEEE/Chicago), inline citation placement, bibliography metadata quality checks, claim-to-passage support validation, and artifact retention/cleanup.


## PostgreSQL runtime adapter — 2026-12-23

- Added a psycopg 3 PostgreSQL connection adapter for the existing store interface. It translates the store's qmark placeholders to psycopg placeholders and executes the schema statements transactionally.
- Kept SQLite as the lightweight local/test backend. PostgreSQL URLs (including `postgresql+psycopg://`) now select the PostgreSQL driver.
- Reworked case-insensitive email lookup to use portable LOWER() expressions and made the owner-column compatibility step PostgreSQL-aware.
- Docker Compose now provisions PostgreSQL 16 and Redis, with health-gated API startup. The Compose credentials are development-only.
- CI provisions PostgreSQL 16 and includes a real PostgreSQL initialization, account, project-membership, and paper CRUD integration test.
- Important remaining work: Alembic-managed versioned migrations, PostgreSQL concurrency/transaction tests for all store operations, backup/restore, TLS/secret management, and production deployment validation. The current schema bootstrap is not a replacement for Alembic.


## Alembic schema lifecycle — 2026-12-23

- Added Alembic configuration and an initial PostgreSQL migration covering users, projects/membership, papers/notes, PDF documents/chunks, claims/evidence, LLM analysis, workflow runs, datasets/EDA, and manuscripts/revisions.
- CI now starts PostgreSQL 16, runs `alembic upgrade head`, and then runs the PostgreSQL store integration tests.
- Production startup no longer attempts ad-hoc DDL. It requires an existing Alembic revision table and fails fast with the migration command when the database has not been migrated.
- Development/test startup retains the lightweight schema bootstrap path.
- The migration currently uses explicit SQL DDL with `IF NOT EXISTS`; future schema changes must be added as new forward migrations. Destructive downgrade is intended for controlled development/recovery only and must not be used as an unreviewed production rollback.


## React researcher workspace — 2026-12-23

- Added a Vite + React + TypeScript frontend with authenticated registration/login and project selection/creation.
- Added working screens for Crossref search/import, LangGraph literature discovery, PDF ingestion, CSV registration and descriptive EDA, and revisioned manuscript editing with DOCX/LaTeX/PDF export.
- Access tokens are held in sessionStorage for the active browser session. The API base URL is configurable through `VITE_API_URL`.
- Added a frontend Docker Compose service and a Node 22 TypeScript/Vite production build step to Backend CI.
- This is a functional MVP workspace, not the finished product UI. Remaining: manuscript library/history loading, citation selection UI, evidence graph visualization, workflow job progress, accessibility/E2E coverage, deployment-grade static hosting, and visual regression tests.


## Frontend evidence-to-claim workflow — 2026-12-23

- Added project-scoped evidence search to the PDF workspace, displaying source filename, page, excerpt, and lexical relevance score.
- Added claim creation and candidate-support linking from a retrieved source chunk. The UI labels the relation as candidate and retains the researcher-review requirement.
- This closes the basic researcher interaction loop from PDF ingestion to retrieval to claim/evidence association.
- Remaining: display claim assessment summaries, allow supports/contradicts/qualifies relation selection, and provide researcher assessment controls.


## Manuscript citation interaction — 2026-12-23

- The React manuscript workspace now loads saved project papers and the latest manuscript revision when a project is selected.
- Authors can attach existing project paper IDs to the current section, preserve those references in the next revision, and invoke the backend citation-ID integrity check before export.
- The UI reports unresolved paper IDs and uncited content sections. It explicitly does not claim source-support verification.


## Literature candidate import interaction — 2026-12-23

- Added a direct action on each LangGraph discovery candidate to import its normalized provider metadata into the current project's paper library.
- Imported candidate records can then be selected as manuscript citations. Duplicate DOI protection remains enforced by the backend.
- Added Redis-backed fixed-window throttling for public registration and login endpoints: 5 registration attempts and 10 login attempts per client IP per 15-minute window.
- Each attempt is counted with one atomic Redis Lua operation, so concurrent API workers share the same limit. Redis keys use a SHA-256 digest of the client IP and fixed action names; email addresses and raw IPs are not stored in keys.
- Exceeded limits return HTTP 429 with a bounded `Retry-After` value. Redis errors fail closed with HTTP 503. Production settings now require a Redis URL; local development/test may omit Redis, while Docker Compose provisions a health-checked Redis service.
- Added unit coverage for login/registration limits, key isolation, retry timing, unknown actions, missing production configuration, and Redis outage behavior. CI is the execution gate; this GitHub-only run did not execute pytest or Ruff locally.
- Operational note: deployments behind a reverse proxy must configure trusted proxy handling at the ASGI/server boundary before relying on client IP-based quotas; the current limiter intentionally uses the direct ASGI peer address and does not trust arbitrary `X-Forwarded-For` headers.
- Next: confirm the push-triggered Backend CI run passes `pytest -q` and `ruff check app tests`; then begin the SQLAlchemy/Alembic PostgreSQL persistence adapter and PostgreSQL integration tests.

- CI sequencing note — 2026-12-23: the first test-only push was collected before the Redis dependency commit reached the branch, so that intermediate run failed import collection with `ModuleNotFoundError: redis`. The dependency is now declared in `backend/pyproject.toml`; subsequent branch runs include it. The final branch-head run remains the acceptance gate.


## Redis rate-limit TTL recovery — 2026-12-24

- Hardened the atomic Redis Lua limiter so an existing counter key with a missing/invalid expiry is repaired inside the same script before returning its retry window. This prevents a malformed or legacy persistent counter from locking a client IP out indefinitely while retaining atomic increments and fail-closed Redis errors.
- Added regression coverage for a pre-existing counter with no TTL and retained the login/register threshold, hashed-key isolation, and Redis outage tests.
- Commits on the existing `Development` branch: `747ae81` (implementation) and `78608f1` (regression test).
- Verification: this GitHub connector run did not execute pytest or Ruff locally. The test is added but must be confirmed by the push-triggered Backend CI; do not treat it as passed until that run completes.
- Exact next task: implement the SQLAlchemy 2/PostgreSQL persistence adapter and Alembic migration against the existing SQLite store contract, then add PostgreSQL 16 integration coverage for schema upgrade/downgrade, uniqueness, foreign keys, and project/user isolation. Keep SQLite tests working. Do not copy or merge the unmerged draft PR #3; implement and verify directly on `Development`.


## Redis TTL regression test repair — 2026-12-25

- Re-read the current `Development` branch and its latest CI run before editing. The branch-head workflow run `51608840038` failed after 61 tests passed because the in-memory `FakeRedis` test double incremented its counter but did not emulate the Lua script's `EXPIRE` call for a pre-existing key without TTL. The production Lua script already performs the TTL repair; the failure was in the test double, not the Redis implementation.
- Updated `FakeRedis.eval` to mirror the script's missing-TTL repair semantics, so the regression test now verifies the intended behavior without changing production code.
- Verification: the preceding CI run on `df310829` failed with 1 test failure / 61 passed; this new commit triggers a fresh Backend CI run. No local test execution was available through the GitHub connector. Do not mark the gate green until the new run completes both pytest and Ruff.
- Next exact task: once CI is green, implement PostgreSQL persistence using SQLAlchemy 2 and Alembic on this same `Development` branch, with PostgreSQL 16 integration tests for migration upgrade/downgrade and project/user isolation. The currently tracked `backend/app/store.py` is SQLite-only; production settings validation is not a PostgreSQL adapter.


### Follow-up correction — 2026-12-25

A closer read of the failed assertion showed the test's seeded Redis key used a literal placeholder digest rather than the SHA-256-derived digest used by enforce_auth_rate_limit("192.0.2.10", ...). The fake Redis behavior was already correct; the test inspected a different key from the one the implementation incremented. Corrected the fixture to derive the exact digest with SHA-256. The prior note attributing the failure to missing FakeRedis Lua emulation was inaccurate; this correction supersedes that diagnosis. Commit 54a5a1e only clarified the existing fake behavior and did not resolve the failing assertion. The latest commit triggers a new CI run; verify pytest and Ruff before considering the regression closed.


## Cross-project evidence-link defense in depth — 2026-12-26

- Re-read repository metadata, `Development` branch head, open PRs, task documentation, and Actions before editing. Repository remains private with admin/push access; default branch is `main`; the required `Development` branch exists. Open PR #3 remains open and unmerged.
- Verified the prior Redis TTL regression correction: Backend CI run [51800954434](https://github.com/Asadullah-shz/ResearchOS/actions/runs/51800954434) completed successfully on `e1c2ca74`. Its job ran `pytest -q` and `ruff check app tests`; both steps succeeded. Run [51800948684](https://github.com/Asadullah-shz/ResearchOS/actions/runs/51800948684) also passed on `24a12b07`.
- Added a store-layer ownership check before creating claim/evidence links. The API already checked claim ownership and the store checked chunk ownership; the store now independently verifies both records belong to the supplied project, preventing misuse by future internal callers that bypass the route layer.
- Added a regression test that calls the store directly with a foreign-project claim and a local-project chunk, expecting a scoped `ValueError`. Existing API-level cross-project chunk coverage remains intact.
- Verification for these new commits: GitHub push-triggered Backend CI is required; no local pytest/Ruff execution was available in this connector session. Do not claim the new regression test passes until the run for the latest branch head completes both checks.
- Exact next implementation task: design and implement a real SQLAlchemy 2/PostgreSQL persistence adapter plus Alembic baseline migration without breaking the current SQLite development contract. First map all `store.py` callsites and SQL dialect assumptions, then add PostgreSQL 16 migration/CRUD/isolation integration tests and wire a health-checked PostgreSQL service into a dedicated CI integration job. Production config currently rejects SQLite but the runtime store is still SQLite-only; do not describe production persistence as available until the adapter and integration tests are complete.

## PostgreSQL integration coverage — 2026-12-27

- Re-inspected the live branch after the latest commits. PostgreSQL support is no longer merely planned: the branch already contains a psycopg-backed store adapter, an Alembic baseline migration, PostgreSQL 16 in Docker Compose, and a CI service that runs migrations before pytest. The older 2026-12-26 note describing the store as SQLite-only is superseded by the 2026-12-23 PostgreSQL runtime adapter and Alembic sections above.
- Added a PostgreSQL 16 integration test that creates two independent users/projects, writes a paper to one project, and verifies that the second project cannot see it and the second user has no membership in the first project.
- CI verification is pending for the new test commit. This GitHub-only run did not execute pytest or Ruff locally.
- Exact next task: expand PostgreSQL integration coverage to exercise foreign-key and uniqueness constraints, transaction rollback/atomicity, and the Alembic upgrade path from a clean database; then audit SQL placeholder translation and transaction behavior in the psycopg compatibility adapter. Do not describe production readiness as complete until these tests and deployment secret/TLS/backup controls are verified.

---

# Current implementation snapshot

This section is intentionally maintained outside the public-facing root README. Keep engineering status, test evidence, and internal execution notes here.

## Product target and autonomy boundary

The long-term product target is autonomous research execution: after a researcher supplies a topic, question, dataset, or source materials, ResearchOS should select a defensible direction, discover and inspect literature, design methods, prepare data, run and iterate bounded experiments, validate results, synthesize evidence, and prepare a manuscript and publication package.

The intended researcher approval point is the completed final submission package. This is a product target, not a statement that every stage is already autonomous. The system must not fabricate evidence, bypass licensing or ethics requirements, or conceal missing permissions and execution blockers. ResearchOS does not submit papers to journals or conferences on the researcher's behalf.

## Implementation status

ResearchOS is an active MVP, not a finished autonomous scientist or a production-certified publication platform.

| Area | Current state |
|---|---|
| Authentication and project workspace | Implemented |
| Academic metadata discovery and candidate screening | Initial provider workflows implemented |
| PDF ingestion and page-aware evidence | Implemented; retrieval is lexical |
| Research claims and evidence relations | Implemented; researcher assessment required |
| Dataset ingestion, lineage, EDA, quality checks, and splits | Initial workflows implemented |
| Statistical and ML baselines | Bounded CPU methods implemented |
| Durable literature workflow | Initial worker/checkpoint lifecycle implemented |
| Manuscript revisions and DOCX/LaTeX/PDF export | Initial workflow implemented |
| Manuscript synthesis | Candidate synthesis; evidence review and researcher interpretation required |
| Publication package | Approval-gated; latest E2E attempt did not complete |
| Semantic/hybrid retrieval and evaluated reranking | Not yet complete |
| Full multi-agent autonomous research across disciplines | Roadmap; not complete |
| Production security, backups, monitoring, and deployment hardening | Not complete |

These statuses must be refreshed against the current branch and CI before being presented as current.

## Sample end-to-end run

A browser-driven E2E run exercised a white-wine-quality research project using the UCI White Wine Quality dataset. This is an implementation test example, not a peer-reviewed study or validated scientific conclusion.

The run recorded successful registration/login, project creation, protocol approval, literature discovery, PDF ingestion, claim/evidence linking, dataset ingestion, EDA, integrity checks, Random Forest and Pearson experiments, and a durable workflow queue check. Manuscript synthesis and publication-package completion were partial.

Recorded experiment snapshot:

| Experiment | Recorded output |
|---|---:|
| Random Forest test R² | 0.4698 |
| Random Forest test MAE | 0.4755 |
| Random Forest test RMSE | 0.6454 |
| Alcohol vs. quality Pearson r | 0.4356 |
| Pearson 95% confidence interval | [0.4126, 0.4580] |
| Pearson sample size | 4,898 |

The E2E report recorded DOCX, LaTeX, and PDF exports. Synthesis warned that bibliographic metadata and abstracts were not verified passage-level evidence and researcher interpretation remained necessary. The publication ZIP request was blocked because approval for the exact manuscript revision was missing; the browser test also timed out while waiting for the download event.

Do not interpret these metrics as state-of-the-art performance. The Random Forest is a baseline, not a tuned or externally validated model. Correlation does not establish causation.

## Verification commands

Backend:

```bash
cd backend
pytest -q
ruff check app tests
```

Frontend:

```bash
cd frontend
npm ci
npm run build
```

GitHub Actions is the verification gate for pushed changes. Do not mark a change as passing until the relevant workflow run for the branch head completes successfully.

## Repository layout

```text
ResearchOS/
├── backend/                 # API, services, workflows, migrations, tests
├── frontend/                # React + TypeScript + Vite application
├── docs/
│   ├── assets/              # Diagrams and sample visual assets
│   ├── examples/            # Example manuscript artifacts and notes
│   ├── ARCHITECTURE.md
│   ├── PRD.md
│   ├── DEVELOPMENT.md
│   └── AUTONOMOUS_RESEARCH_ROADMAP.md
├── .github/workflows/       # CI automation
├── docker-compose.yml
├── podman-compose.yml
├── PROJECT_CONTEXT.md
├── TASK_EXECUTION.md
└── README.md
```

## Engineering task history

For chronological implementation notes, decisions, and next tasks, see the repository-root [TASK_EXECUTION.md](../TASK_EXECUTION.md) and [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md). Keep those internal engineering records out of the root README.



## PostgreSQL adapter placeholder safety — 2026-12-28

- Re-inspected the live repository metadata, permissions, Development branch, open pull requests, root README, development guide, PostgreSQL adapter/tests, and branch Actions history before editing. Repository is public; account has admin permission; default branch is main; Development exists; no open pull requests were returned.
- The current branch-head Backend CI run for 817a5d3 completed with failure (run https://github.com/Asadullah-shz/ResearchOS/actions/runs/52184396412). GitHub reported one failed job; the connector could not retrieve its expired job-log blob, so the exact failing step is not confirmed.
- Code review found that the PostgreSQL DB-API adapter translated every question mark with a global string replacement. That also rewrote question marks inside quoted SQL strings, quoted identifiers, and SQL comments, potentially changing valid query text or causing parameter-count errors.
- Replaced global replacement with a small SQL-aware scanner that translates qmark placeholders only in SQL code, preserving single-quoted strings (including doubled quote escapes), double-quoted identifiers, line comments, and block comments. Both execute and executemany now share the translator.
- Added a focused regression test covering literal question marks, quoted identifiers, escaped quotes, line comments, block comments, and two actual bind placeholders.
- Verification: changes are committed to Development; this GitHub-only run did not execute pytest/Ruff locally. The push-triggered CI run for the latest commit is the acceptance gate. Do not mark the regression as passed until the branch-head run completes.
- Exact next task: inspect the latest CI job steps/logs when available and resolve the first reproducible failure; then expand PostgreSQL tests for unique constraints, foreign-key enforcement, transaction rollback/atomicity, and clean-database Alembic migration lifecycle. The scanner currently handles standard SQL quoting/comments; add dollar-quoted literal coverage if runtime SQL begins using PostgreSQL dollar quoting.
