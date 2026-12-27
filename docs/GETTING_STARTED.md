# ResearchOS — Getting Started

This guide contains installation, configuration, local run, and verification commands. The root [README](../README.md) is intentionally product-focused and does not duplicate operational instructions.

## Prerequisites

- Git
- Python 3.12+
- Node.js 22+
- Docker Engine/Desktop with the Compose plugin, or Podman with a compatible Compose provider

## Clone and configure

```bash
git clone https://github.com/Asadullah-shz/ResearchOS.git
cd ResearchOS
```

Copy the example environment file and configure the values required by your deployment:

**macOS / Linux**
```bash
cp .env.example .env
```

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Review `.env.example` and provide required secrets and provider credentials. Never commit `.env`, API keys, access tokens, private papers, or private datasets.

## Run the complete stack

From the repository root:

```bash
docker compose up --build
```

For a Podman installation using the repository's Podman Compose file:

```bash
podman-compose -f podman-compose.yml up --build
```

Local service endpoints:

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| API | http://localhost:8000 |
| Interactive API documentation | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Stop the stack with `Ctrl+C`. To stop and remove containers created by Compose:

```bash
docker compose down
```

## Run services separately

### Backend API

**macOS / Linux**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

**Windows PowerShell**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

### Frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

The frontend API endpoint can be configured with `VITE_API_URL`. Use the API URL appropriate to your local or deployed environment.

## Run verification checks

### Backend tests and lint

```bash
cd backend
pytest -q
ruff check app tests
```

### Frontend production build

```bash
cd frontend
npm ci
npm run build
```

GitHub Actions is the verification gate for pushed changes. A command passing locally does not replace the branch-head CI result.

## Related technical documentation

- [Development guide and implementation status](DEVELOPMENT.md)
- [System architecture](ARCHITECTURE.md)
- [Product requirements](PRD.md)
- [Autonomous research roadmap](AUTONOMOUS_RESEARCH_ROADMAP.md)

## Troubleshooting and safety

- Confirm Docker/Podman and its Compose provider are installed and running before starting the stack.
- Check that required environment values are configured in `.env`.
- Do not expose the development Compose credentials or development secrets in a public deployment.
- Production deployment requires the security, backup, monitoring, TLS, and operational hardening described in the development guide; a successful local startup is not production-readiness evidence.
