# Smart Attendance System

A consent-based attendance app with encrypted face embeddings, CPU-oriented
InsightFace recognition, randomized blink/head-turn liveness challenges, session
management, reports, and privacy administration.

> **Important:** Face liveness is a mitigation, not a guarantee against sophisticated
> spoofing. Do not use this as the sole basis for high-impact decisions. Accuracy and
> CPU latency have not been measured on a real dataset or deployment device; no
> performance claims are implied.

## Architecture

```mermaid
flowchart LR
    UI[React + Vite dashboard] -->|JWT REST / WebSocket| API[FastAPI]
    API --> Auth[Role auth and rate limits]
    API --> Face[InsightFace CPU recognition]
    API --> Live[MediaPipe blink / head-turn challenge]
    API --> DB[(PostgreSQL or SQLite)]
    Face --> Enc[Fernet-encrypted embeddings]
    Enc --> DB
    API --> Audit[Audit, erasure, retention]
    Audit --> DB
```

More detail is in [docs/architecture.md](docs/architecture.md).

## Local setup (Windows PowerShell)

Use Python 3.11. The repository includes no model weights or sample faces.

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Copy-Item .env.example .env
```

Generate secrets and put them in `.env`. Fernet keys must remain stable for the
embeddings they protect:

```powershell
$env:SECRET_KEY = & .\venv\Scripts\python.exe -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(48))"
$env:EMBEDDING_KEY = & .\venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; import sys; sys.stdout.write(Fernet.generate_key().decode())"
$env:CONTENT = Get-Content .env -Raw
$env:CONTENT = $env:CONTENT -replace '(?m)^SECRET_KEY=.*$', "SECRET_KEY=$env:SECRET_KEY"
$env:CONTENT = $env:CONTENT -replace '(?m)^EMBEDDING_KEY=.*$', "EMBEDDING_KEY=$env:EMBEDDING_KEY"
Set-Content .env $env:CONTENT
```

These commands write the generated secrets directly into `.env`; do not commit it. For webcam recognition and
enrollment, install the optional CPU vision dependencies:

```powershell
.\venv\Scripts\python.exe -m pip install -r backend\requirements-ml.txt
```

InsightFace downloads its model on first use. Check model licensing and the terms for
any dataset before using it. For PostgreSQL, set `DATABASE_URL` in `.env` to a
`postgresql+psycopg://...` URL; SQLite is the local default.

Initialize the database and create the first administrator:

```powershell
alembic -c backend\alembic.ini upgrade head
$env:ADMIN_USERNAME = "admin"
$env:ADMIN_PASSWORD = "replace-with-a-long-unique-password"
.\venv\Scripts\python.exe -m backend.scripts.create_admin
```

Start the services in separate terminals:

```powershell
uvicorn app.main:app --app-dir backend --reload
```

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Webcam access is available on localhost or HTTPS.
The WebSocket sends a randomized challenge before attendance can be recorded.

## Docker

Copy and edit `.env`, including fresh `SECRET_KEY`, `EMBEDDING_KEY`,
`POSTGRES_USER`, and `POSTGRES_PASSWORD` values, then run:

```powershell
docker compose up --build
```

The backend runs Alembic migrations during startup. Create the first admin in the
backend container after it is healthy by setting `ADMIN_USERNAME` and
`ADMIN_PASSWORD` and running:

```powershell
docker compose exec -e ADMIN_USERNAME=admin -e ADMIN_PASSWORD=replace-with-a-long-unique-password backend python -m backend.scripts.create_admin
```

Do not expose the development ports directly to the public internet.

## Features

- Admin-managed people with explicit consent and consent timestamps.
- Five to ten enrollment samples with one-face, size, brightness, and blur checks.
- Encrypted embeddings; no raw images stored unless `STORE_RAW_IMAGES=true`.
- WebSocket recognition at `/api/v1/ws/recognize`; sends token and session ID first,
  then base64 webcam frames. CPU frame downscaling and skipping are configurable.
- Random blink-twice / turn-left / turn-right liveness prompt. Challenge checks reduce
  simple printed-photo replay, but are not proof of identity.
- Sessions automatically mark present/late after a successful live match; ended
  sessions are swept for absent records every minute.
- Filtered attendance, daily/monthly reports, low-attendance alerts, CSV/XLSX export.
- Admin role management, audit events, separate biometric erasure, full right-to-
  erasure, and a persisted retention policy with scheduled cleanup.
- JWT authentication and process-local rate limits for login and recognition.

## Evaluation

Prepare a CSV from a consented, labeled test set with columns `label,similarity`,
where `label` is `genuine` or `impostor` and similarity is in `[0,1]`.

```powershell
.\venv\Scripts\python.exe backend\scripts\evaluate.py --input path\to\labeled.csv --threshold 0.45 --chart evaluation.svg
```

The script writes accuracy, precision, recall, FAR, FRR, and a threshold-vs-FAR/FRR
SVG chart. Example results are intentionally not fabricated:

| Metric | Measured result |
|---|---|
| Accuracy | Not measured |
| Precision | Not measured |
| Recall | Not measured |
| FAR | Not measured |
| FRR | Not measured |
| CPU latency per frame | Not measured |

Use representative lighting, camera, demographic, and spoof conditions. Choose the
recognition threshold only after validating the actual operating point and fairness
implications.

## Development and testing

```powershell
.\venv\Scripts\python.exe -m pytest
.\venv\Scripts\python.exe -m ruff check .
.\venv\Scripts\python.exe -m pre_commit install
Set-Location frontend
npm run build
```

The Python test suite has a 70% coverage gate. Tests use an isolated SQLite database
and mocked face-model outputs; they do not prove model accuracy or physical anti-
spoof effectiveness.

### Manual webcam and dataset checks

1. Start the API and frontend, sign in, and create a class session with a current
   start/end window.
2. Register a consenting test person, allow webcam access, and capture 5–10 samples
   under varied but realistic lighting. Confirm enrollment stores vectors, not frame
   files (unless raw retention was deliberately enabled).
3. Open Live recognition, choose the active session, and complete the displayed
   blink/head-turn challenge. Confirm one present/late row appears.
4. Repeat quickly and after the configured cooldown; confirm no duplicate session
   row is created. Try an unregistered face and a static print/phone image, and record
   the outcomes without treating a pass as a security guarantee.
5. Let a session end or use its close action; confirm absent records appear.
6. Run `backend\scripts\evaluate.py` against your labeled genuine/impostor CSV and
   retain the generated metrics and chart with test-set provenance.
7. Test CSV/XLSX export, retention policy updates, biometric-only deletion, and full
   erasure. Confirm raw retained images are removed if opt-in storage was enabled.
