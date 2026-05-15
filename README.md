# TaskFlow

TaskFlow is a multi-tenant team task management backend: companies use isolated workspaces, membership is explicit, and tasks support assignments, priorities, comments, and file attachments. This repository implements the take-home API with **MySQL** (via PyMySQL), FastAPI, SQLAlchemy, Alembic, JWT auth, Redis caching, and Docker Compose for local development.

## Tech stack

- Python 3.12, FastAPI, Pydantic Settings
- MySQL 8 + SQLAlchemy 2.x + Alembic
- Redis (health check + cache for workspace payloads and paginated task lists)
- JWT access/refresh tokens (python-jose), bcrypt (passlib)
- pytest + httpx `TestClient`

## Quick start (Docker Compose)

1. Copy environment template and adjust secrets:

   ```bash
   cp .env.example .env
   ```

2. Start MySQL, Redis, and the API:

   ```bash
   docker compose up --build
   ```

3. On first boot the container runs `alembic upgrade head` (see `docker/entrypoint.sh`) so schema is applied automatically.

4. Open interactive docs: `http://localhost:8000/docs`

5. Health check (DB + Redis): `http://localhost:8000/health`

Default Compose database URL uses the `mysql` service hostname and creates `taskflow_test` via `docker/mysql-init/01-databases.sql` for local pytest from the host.

## Running tests

Tests expect a **MySQL** database named `taskflow_test` and a Redis instance (database index `15` by default to avoid clobbering dev data).

From the project root, with services running (`docker compose up -d mysql redis`) or using your own instances:

```bash
pip install -r requirements.txt
pytest
```

Override URLs if needed:

```bash
set TEST_DATABASE_URL=mysql+pymysql://root:rootpassword@127.0.0.1:3306/taskflow_test?charset=utf8mb4
set TEST_REDIS_URL=redis://127.0.0.1:6379/15
pytest
```

Or inside the app container (use the **test** database created by `docker/mysql-init` so you do not wipe the primary `taskflow` schema):

```bash
docker compose exec -e TEST_DATABASE_URL=mysql+pymysql://root:rootpassword@mysql:3306/taskflow_test?charset=utf8mb4 app pytest
```

## API map (all under `/api/v1` unless noted)

| Area | Endpoints |
|------|-----------|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh` |
| Profile | `GET /me`, `GET /users/me` |
| Workspaces | `POST/GET /workspaces`, `GET/PATCH /workspaces/{id}`, `POST /workspaces/{id}/invites`, `DELETE /workspaces/{id}/members/{user_id}` |
| Tasks | `POST/GET /workspaces/{id}/tasks`, `GET/PATCH/DELETE .../tasks/{task_id}`, `POST .../tasks/{task_id}/status` |
| Comments | `POST/GET .../tasks/{task_id}/comments` |
| Attachments | `POST .../tasks/{task_id}/attachments` (multipart), `GET /attachments/{attachment_id}` (download) |
| System | `GET /health` (root, not versioned) |

## Design notes

- **Layering**: routers stay thin; services enforce rules; repositories isolate SQLAlchemy queries.
- **IDOR prevention**: every workspace-scoped action loads membership (or ownership) before returning or mutating data. Attachments resolve through the parent task and workspace membership.
- **Roles**: `workspaces.owner_id` is the canonical owner for destructive/admin actions; `workspace_members.role` mirrors membership (`owner` for the creator).
- **Invites**: existing users are added immediately and emailed; unknown emails create a pending invite row and Mailtrap-friendly SMTP hooks. When the invited address later registers, pending invites are accepted in `AuthService`.
- **Task workflow**: status changes use `POST .../status` with strict transitions `todo → in_progress → review → done`. General `PATCH` updates other fields without bypassing that workflow.
- **Caching**: Redis stores JSON for workspace details and paginated task list fingerprints; cache keys are invalidated on workspace or task mutations.
- **Files**: stored on disk under `UPLOAD_DIR` (mounted volume in Compose). Swapping to S3 would replace `TaskService.save_attachment` / download paths only.

## Known limitations / next steps

- Refresh tokens are stateless (no server-side revocation table).
- Email delivery is synchronous (acceptable for the exercise; Celery/queue would be next).
- Rate limiting, audit log, WebSockets, and S3 storage are noted as optional stretch goals in the brief.

## AI usage

This submission was developed with AI assistance; every module is written to be straightforward to walk through in a technical interview (clear naming, explicit checks, minimal cleverness).
