# QueueLive

A live token queue for clinics. Patients take a token on their phone and watch their place in
the queue; the waiting-room TV and the staff desk update at the same moment, without a refresh.

## Run it

You need Docker with Docker Compose, and a [Neon](https://neon.tech) PostgreSQL database.

```sh
cp .env.example .env        # then set DATABASE_URL, the password and the secret
docker compose up --build
```

| URL | Who it is for |
| --- | --- |
| http://localhost:8080/join | Patients: enter a name, pick a doctor, get a token |
| http://localhost:8080/status/{publicId} | One patient's place in the queue |
| http://localhost:8080/display | Waiting-room TV |
| http://localhost:8080/staff | Staff; sign in with `STAFF_PASSWORD` from `.env` |
| http://localhost:8080/api/docs | API reference |

`docker-compose.yml` reads only environment variables: `DATABASE_URL`, `STAFF_PASSWORD`,
`JWT_SECRET` and, optionally, `APP_PORT`. Set them in your shell or CI, or keep them in `.env`,
which Compose loads by itself. `.env.example` is just a template.

If port 8080 is in use, set `APP_PORT` in `.env`. Three sample doctors are added on first start.

`DATABASE_URL` is the connection string from the Neon console, pasted unchanged. Pooled and
direct strings both work. Tables are created in that database on first start, and the data stays
there when the containers are removed. With all pages idle the app sends Neon no queries, so
its compute can suspend; the first request afterwards is slower while it wakes.

## Demo (2 minutes)

1. Open `/display` and `/staff` side by side, and sign in to `/staff`.
2. On a phone or in a third window, open `/join` and get a token for Dr. Ananya Rao.
   The number appears on the display under "Next".
3. In `/staff`, add two walk-ins for the same doctor.
4. Press **Call next**. The display flashes the number and the patient's page says "It's your turn".
5. Press **Mark done**, then **Call next** again.
6. Press **Skip**, then **Recall** the skipped patient. They return to their original place.
7. Run `docker compose restart backend`. Every page shows "Reconnecting…", then "Live" again
   with the queue intact.

## Architecture

```mermaid
flowchart LR
  P["Patient phone<br/>/join, /status"] --> N
  T["Waiting-room TV<br/>/display"] --> N
  S["Staff desk<br/>/staff"] --> N
  N["Nginx<br/>React build + proxy"] -->|"/api"| R["REST routers"]
  N -->|"/ws"| M["WebSocket manager<br/>(in memory)"]
  subgraph B["Backend: one Uvicorn worker"]
    R --> Q["Queue service"]
    R -->|"after commit"| M
  end
  Q -->|"row lock, commit"| D[("Neon PostgreSQL")]
  M -->|"read snapshot"| D
```

```
backend/app/
  routers/     HTTP and WebSocket endpoints
  services/    queue.py changes the queue; snapshot.py reads it
  websocket/   connection manager
  models.py    tables and constraints
frontend/src/
  pages/       one file per screen
  lib/         API client and reconnecting WebSocket
```

### How it behaves

- **Concurrency.** Every change first locks the doctor's row, so changes to one queue happen one
  at a time. Behind that, the database enforces unique token numbers per doctor and day, and at
  most one `serving` token per doctor.
- **Call next** is refused (409) while someone is being served. Finishing the current patient
  automatically would let a double click skip someone.
- **Recall** keeps the original number, so the patient goes ahead of anyone with a higher one.
- **Estimated wait** is people ahead × the doctor's average over their last 10 consultations
  (fewer if there have been fewer, 8 minutes if none). The patient being served counts as ahead.
- **New day.** Numbers restart at midnight Asia/Kolkata and open screens clear by themselves.
  Unfinished tokens from the day before can no longer be called.
- **Privacy.** Names appear only in the staff API. The display and WebSocket messages carry
  token numbers only.

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Health, including the database |
| `GET /api/health/live` | Process only; used by the container health check so Neon can suspend |
| `GET /api/doctors` | List doctors |
| `GET /api/doctors/{id}/queue` | Public queue snapshot |
| `POST /api/tokens` | Join a queue: `{"name", "doctor_id"}` |
| `GET /api/tokens/{publicId}` | One token's status |
| `POST /api/staff/login` | `{"password"}` → JWT, valid for 12 hours |
| `GET /api/staff/doctors/{id}/tokens` | Today's tokens, with names |
| `POST /api/staff/doctors/{id}/call-next` | Call the next patient |
| `POST /api/staff/doctors/{id}/walk-ins` | Add a walk-in: `{"name"}` |
| `POST /api/staff/tokens/{publicId}/done`, `/skip`, `/recall` | Change a token |
| `WS /ws/queue/{doctor_id}` | Snapshot on connect and after every change |

All `/api/staff` endpoints except login need `Authorization: Bearer <JWT>`.

## Tests

```sh
docker compose --profile test run --rm --build tests
```

They use a temporary PostgreSQL container, never your Neon database. Remove it afterwards with
`docker compose --profile test down`.

## Development without Docker

Needs [uv](https://docs.astral.sh/uv/) (it fetches Python 3.12), Node 24 and a filled-in `.env`.

Backend, in one terminal:

```sh
cd backend
uv venv --python 3.12
uv pip install -r requirements-dev.txt
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --reload
```

The app reads `.env` from the project folder; real environment variables take priority.

Frontend, in a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` and `/ws` to port 8000.

## Limits to know about

- **Run one backend worker.** Open WebSockets are tracked in that process's memory. To run more
  workers or replicas, publish changes through Redis pub/sub so that every process can notify
  its own clients.
- **No migrations.** Tables are created at startup. Add Alembic before changing the schema of a
  database that holds real data.
- **Use HTTPS in production.** Nginx serves plain HTTP here; put a TLS proxy in front of it.
- **One shared staff password.** There are no individual staff accounts or audit log.
