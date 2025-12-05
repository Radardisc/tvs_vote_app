# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **full-stack voting application** consisting of two main components:

1. **backend_py/**: FastAPI-based voting backend with Keycloak authentication, PostgreSQL database, and TVS (Transaction Voting Service) integration
2. **frontend_react/**: React-based voting frontend with Vite build system and pluggable authentication

The application manages voting lifecycles for 4 vote types (single_choice, multiple_choice, ranked_order, point_distribution) with time-based scheduling, department organization, and distributed vote execution via TVS cluster integration.

### Architecture

```
tvs_vote_app/
├── backend_py/           # FastAPI backend (Python)
│   ├── src/              # Application source code
│   ├── test/             # Pytest test suite
│   └── CLAUDE.md         # Backend-specific documentation
├── frontend_react/       # React frontend (JavaScript/Vite)
│   ├── src/              # React components and auth
│   ├── build/            # Production build output
│   └── CLAUDE.md         # Frontend-specific documentation
└── docker-compose.yml    # Docker orchestration for entire stack
```

**Backend acts as:** Vote scheduling layer, lifecycle management, frontend-facing simplified API, bridge to TVS distributed voting cluster

**Frontend provides:** User interface for vote creation, submission, and results viewing with pluggable authentication (Keycloak or NoAuth mock)

## Development Commands

### Docker-based Development (Recommended)

```bash
# Start entire stack (PostgreSQL + Backend)
docker-compose up

# Start in detached mode
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop all services
docker-compose down

# Rebuild after code changes
docker-compose up --build
```

The docker-compose setup includes:
- **postgres**: PostgreSQL 15 database on port 5432
- **app**: FastAPI backend on port 8000 (auto-runs migrations on startup)
- **keycloak** (commented out): Optional Keycloak server on port 8080

### Backend Development (backend_py/)

See `backend_py/CLAUDE.md` for comprehensive backend documentation.

```bash
cd backend_py

# Activate virtual environment
source venv/bin/activate

# Run database migrations
python run_alembic.py --env .env.local --command upgrade

# Run tests
pytest

# Start backend server (includes TVS scheduler)
uvicorn src.main:app --reload --port 8000

# Start backend with specific environment
ENV_FILE=.env.local uvicorn src.main:app --reload
```

### Frontend Development (frontend_react/)

See `frontend_react/CLAUDE.md` for comprehensive frontend documentation.

```bash
cd frontend_react

# Start development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

## Multi-Component Architecture

### Integration Flow

1. **Vote Creation**: Frontend → Backend API → PostgreSQL (vote stored with scheduling info)
2. **Vote Starting**: Backend TVS scheduler monitors scheduled_start → Calls TVS `/start_vote` at appropriate time
3. **Vote URLs**: Background worker polls TVS `/vote/{uuid}` → Stores voting URLs when available
4. **Vote Submission**: Frontend → Backend API → Stored in vote_results.submissions
5. **Results Collection**: Background worker fetches TVS `/results/{uuid}` → Aggregated results stored locally

### Environment Configuration

**Backend** (backend_py/.env.local):
- `DATABASE_URL`: PostgreSQL connection
- `KEYCLOAK_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`: Auth configuration
- `TVS_API_URL`: TVS cluster base URL
- `TVS_SYNC_INTERVAL_SECONDS`: Scheduler interval (default: 30)
- `ENABLE_TVS_SCHEDULER`: Enable/disable background scheduler (set to `false` for local dev without TVS)

**Frontend** (frontend_react/.env):
- `VITE_USE_AUTH`: true (Keycloak) or false (NoAuth mock)
- `VITE_BACKEND_URL`: Backend API URL (default: http://localhost:8000)

**Docker** (.env.docker):
- Used by docker-compose for containerized deployment
- Backend uses `postgres` hostname for database connection

### Key API Endpoints

Backend exposes two API layers:

**Primary API** (spec-compliant, root-level):
- `GET /votes?status={active|future|past}`: List votes by status
- `GET /votes/{vote_uuid}`: Get single vote
- `POST /votes`: Create new vote
- `POST /votes/{vote_uuid}/submit`: Submit vote
- `POST /votes/{vote_uuid}/action`: Perform action (preempt/cancel/delete)

**Legacy API** (backwards compatibility):
- `POST /api/v1/votes/create`
- `POST /api/v1/votes/{vote_id}/cancel`
- `POST /api/v1/votes/search/by-department`

**Health Check**:
- `GET /api/health`: No authentication required (Docker/monitoring)

## Deployment Scenarios

The application supports two deployment models:

1. **Local Deployment**: Single TVS node with centralized Keycloak user management
2. **Cluster Deployment**: Distributed TVS cluster with federated authentication (e.g., Twitter login)

See `backend_py/DEPLOYMENT_SCENARIOS.md` for detailed architecture diagrams, authentication flows, and group-based user segmentation.

## Vote Types

All vote types use Pydantic models for validation:

- **single_choice**: Select one option
- **multiple_choice**: Select multiple options (up to maxSelections)
- **ranked_order**: Rank options in order of preference
- **point_distribution**: Allocate points across options

Vote validation happens in `backend_py/src/vote_types.py`, results calculation in `backend_py/src/results_calculator.py`.

## TVS Integration

**TVS Scheduler**: Runs as integrated background task within FastAPI app (starts automatically with uvicorn)

**Synchronization Tasks**:
1. Start scheduled votes → Call TVS `/start_vote`
2. Fetch vote URLs → Poll TVS `/vote/{uuid}`
3. Fetch results → Call TVS `/results/{uuid}` after vote ends

**TVS Schema Compliance**: Canonical API schemas maintained in `../../tvs/api-schemas/`

## Component-Specific Documentation

For detailed information about each component:
- **Backend**: See `backend_py/CLAUDE.md` for database schema, ORM models, authentication, TVS scheduler details, testing, and API implementation
- **Frontend**: See `frontend_react/CLAUDE.md` for build system, pluggable auth providers, React component structure, and backend integration

## Important Notes

- Backend TVS scheduler runs automatically when starting uvicorn (no separate process needed)
- For local development without TVS, set `ENABLE_TVS_SCHEDULER=false` in backend `.env.local`
- Frontend auth mode switches via `VITE_USE_AUTH` (false = NoAuth mock, true = Keycloak)
- Docker setup auto-runs database migrations on container startup
- Both components have their own CLAUDE.md files with detailed component-specific guidance
