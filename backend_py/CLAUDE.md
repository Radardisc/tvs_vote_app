# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a FastAPI-based voting backend application with Keycloak authentication and PostgreSQL database. The application manages voting lifecycles for 4 vote types (single_choice, multiple_choice, ranked_order, point_distribution), allowing creation, submission, cancellation, and querying of votes with time-based scheduling and department organization.

### Relationship to TVS API

This backend acts as a **scheduling and lifecycle management layer** that bridges between a simplified frontend API and the **Transaction Voting Service (TVS)** distributed voting cluster. The canonical API schemas are maintained in `../../tvs/api-schemas/`.

**Architecture Roles:**
- **This Python Backend**: Vote scheduling, lifecycle management, frontend-facing simplified API, vote metadata storage
- **TVS Cluster**: Distributed vote execution (actual voting happens on TFS node cluster)
- **Background Scheduler**: Synchronization worker that manages vote lifecycle between this DB and TVS

**Integration Model:**

1. **Vote Creation**: Frontend creates vote via simplified API → Stored in local DB with scheduling info
2. **Vote Starting**: Background worker monitors scheduled_start times → Calls TVS `/start_vote` at appropriate time
3. **Vote URLs**: Background worker polls TVS `/vote/{uuid}` → Stores voting URLs when available
4. **Results Collection**: Background worker fetches TVS `/results/{uuid}` after vote ends → Stores aggregated results locally

The backend maintains three API layers:
1. **Primary spec-compliant API** (`/votes`) - simplified frontend-facing API for the React application
2. **Legacy API** (`/api/v1/votes`) - maintained for backwards compatibility
3. **TVS Client** (`src/tvs_client.py`) - internal client for communicating with TVS cluster

**Important**: The TVS scheduler runs as an integrated background task within the FastAPI application. When you start uvicorn, both the web server and scheduler run in the same process.

### Deployment Scenarios

This application supports two distinct deployment models:

1. **Local Deployment** (Single Authority): Deployed alongside a single TVS node with centralized user management via Keycloak, role-based authorization
2. **Cluster Deployment** (Multi-Node): Deployed as part of a distributed TVS cluster with federated users (e.g., Twitter login), group-based user segmentation

See **[DEPLOYMENT_SCENARIOS.md](DEPLOYMENT_SCENARIOS.md)** for detailed documentation on:
- Architecture diagrams for both scenarios
- Authentication and authorization flows
- Group-based user segmentation
- Configuration examples
- Keycloak setup for each scenario
- Security considerations

## Development Commands

### Environment Setup
```bash
# Activate virtual environment
source venv/bin/activate

# Install dependencies (if needed)
pip install -r requirements.txt
```

### Database Management

The application uses Alembic for database migrations and requires environment configuration.

```bash
# Run Alembic migrations (use appropriate env file)
python run_alembic.py --env .env.local --command upgrade

# Create a new migration
python run_alembic.py --env .env.local --command revision --message "description"

# Check current migration status
python run_alembic.py --env .env.local --command current

# View migration history
python run_alembic.py --env .env.local --command history

# Downgrade to specific revision
python run_alembic.py --env .env.local --command downgrade --revision <revision_id>
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest test/db/test_queries.py

# Run specific test
pytest test/db/test_queries.py::test_function_name

# Run with verbose output
pytest -v

# Run tests with test environment
ENV_FILE=.env.test pytest
```

### Running the Application

The application includes the TVS scheduler as an integrated background task. Simply start uvicorn:

```bash
# Run with uvicorn (default environment)
uvicorn src.main:app --reload

# Run with specific environment file
ENV_FILE=.env.local uvicorn src.main:app --reload

# Run on specific port
uvicorn src.main:app --reload --port 8000
```

The TVS scheduler starts automatically when the application starts and stops gracefully on shutdown.

**Local Development Without TVS:** If you're developing locally without a TVS node running, set `ENABLE_TVS_SCHEDULER=false` in your `.env.local` file to disable the background scheduler. The API will still work for creating and querying votes, but TVS integration will be skipped.

## Architecture

### Application Structure

- `src/main.py`: Application entry point, sets up FastAPI app with authentication
- `src/fast_api/app.py`: FastAPI app factory and CORS configuration
- `src/fast_api/vote_api.py`: Legacy vote API endpoints (under `/api/v1/votes`) - maintained for backwards compatibility
- `src/fast_api/spec_vote_api.py`: Spec-compliant vote API endpoints (root-level `/votes`) - primary API for frontend
- `src/vote_types.py`: Pydantic models for 4 vote types (single_choice, multiple_choice, ranked_order, point_distribution) with validation
- `src/results_calculator.py`: Vote results aggregation and submission tracking logic
- `src/kc_api.py`: Keycloak authentication logic and token validation
- `src/tvs_client.py`: Client for communicating with TVS cluster API
- `src/tvs_scheduler.py`: Background worker for synchronizing votes with TVS cluster

### Database Layer

- `src/db/database.py`: SQLAlchemy engine and session management
- `src/db/models.py`: ORM models for `Vote` and `VoteLifecycle` tables
- `src/db/queries.py`: Database query functions (all async)
- `src/db/config.py`: Database URL configuration from environment variables
- `src/db/initialize.py`: Database creation and initialization logic
- `src/alembic/`: Alembic migration scripts and environment

### Data Model

The application uses a two-table design with a 1:1 relationship:

- **VoteLifecycle**: Manages the lifecycle of a vote (scheduled/open/closed/cancelled states)
  - Tracks department_path, scheduling, status transitions
  - Records creation metadata (created_by, source)

- **Vote**: Contains the actual vote data
  - Links to VoteLifecycle via `lifecycle_id` foreign key
  - Has a `title` field for display purposes
  - Stores vote_options (JSONB), vote_results (JSONB), vote_metadata (JSONB)
  - Uses schema versioning (schema_version, vote_type, vote_version_id)
  - vote_results contains both submissions and aggregated results:
    ```json
    {
      "submissions": {"user_id": {...submission_data...}},
      "aggregated": {"total_voters": n, "options": {...}}
    }
    ```

### TVS Synchronization Architecture

**Background Worker Pattern:**

The application uses a continuous background scheduler that synchronizes vote lifecycle with the TVS cluster. The scheduler runs in a loop and performs three tasks:

**Task 1: Start Scheduled Votes**
- Query votes where: `scheduled_start <= NOW() AND tvs_sync_status = 'pending'`
- Call TVS `POST /start_vote` with vote specification (including node quorums, auth scheme, duration)
- Store returned `tvs_vote_uuid` in database
- Update `tvs_sync_status` to `'started'`

**Task 2: Fetch Vote URLs**
- Query votes where: `tvs_sync_status = 'started' AND vote_urls IS NULL`
- Call TVS `GET /vote/{uuid}` to check if voting URLs are available
- When available, store `vote_urls` (JSONB) in database
- Update `tvs_sync_status` to `'urls_received'`

**Task 3: Fetch Results**
- Query votes where: `scheduled_end <= NOW() AND tvs_sync_status = 'urls_received'`
- Call TVS `GET /results/{uuid}` to retrieve aggregated results
- Store results in `vote_results.aggregated`
- Update `tvs_sync_status` to `'results_fetched'`
- Implement retry logic with `sync_retry_count` and max retries configuration
- Mark as `'failed'` if max retries exceeded

**Database Fields for TVS Integration:**
- `tvs_vote_uuid` (UUID): The UUID returned by TVS when vote is started
- `vote_urls` (JSONB): URLs returned by TVS for vote casting (e.g., per-node endpoints)
- `tvs_sync_status` (String): One of: `pending`, `started`, `urls_received`, `results_fetched`, `failed`
- `sync_retry_count` (Integer): Number of retry attempts for result fetching
- `last_sync_attempt` (DateTime): Timestamp of last synchronization attempt

**Environment Configuration:**
- `TVS_API_URL`: Base URL for TVS cluster (e.g., `http://node1.example.com:8090`)
- `TVS_SYNC_INTERVAL_SECONDS`: How often the scheduler runs (e.g., `30`)
- `TVS_RESULT_MAX_RETRIES`: Maximum attempts to fetch results before marking as failed (e.g., `10`)
- `TVS_AUTH_SCHEME`: Authentication scheme for vote casting (e.g., `header$X-Voter-Id`)

### Vote Types and Validation

The application supports 4 vote types, each with specific Pydantic models for options, submissions, and results:

1. **single_choice**: Users select one option from a list
   - Options: `SingleChoiceOptions` with list of option strings
   - Submission: `SingleChoiceSubmission` with single `selection` field
   - Results: Vote counts per option

2. **multiple_choice**: Users select multiple options (up to a max)
   - Options: `MultipleChoiceOptions` with options list and `maxSelections` constraint
   - Submission: `MultipleChoiceSubmission` with list of `selections`
   - Results: Vote counts per option (can exceed total_voters)

3. **ranked_order**: Users rank options in order of preference
   - Options: `RankedOrderOptions` with options list and `mustRankAll` boolean
   - Submission: `RankedOrderSubmission` with ordered `rankings` list
   - Results: Rank distribution showing how many voters ranked each option at each position

4. **point_distribution**: Users allocate points across options
   - Options: `PointDistributionOptions` with `totalPoints` and optional `maxPointsPerOption`
   - Submission: `PointDistributionSubmission` with dict mapping options to point values
   - Results: Total points allocated to each option

All validation happens in `src/vote_types.py` using Pydantic models. The `validate_submission_against_options()` function ensures submissions match the vote's configuration. Results calculation is handled by `src/results_calculator.py`.

### Authentication

- Uses Keycloak for authentication via bearer tokens
- `KeycloakAuth` class handles token verification
- `KeycloakClientConfig` manages Keycloak connection configuration
- Token validation happens via Keycloak's introspection endpoint
- Configuration loaded from environment files (`.env.local` for dev, `.env.test` for testing)

**Authorization:**
- **Role-based**: Realm and client roles extracted from token, mapped to power levels (admin=100, manager=50, user=10)
- **Group-based**: Keycloak groups extracted from token for user segmentation (e.g., `/crypto`, `/sports`)
- **Power levels**: Can be calculated from roles, groups, or both combined
- **Authorization helpers**: `require_role()`, `require_group()`, `require_any_group()`, `require_power_level()`
- See `src/fast_api/keycloak_auth.py` and `src/fast_api/auth.py` for implementation details

### Testing

- Tests use pytest with session-scoped fixtures
- `test/conftest.py`: Provides `api_server` fixture that starts FastAPI server on port 8222
- Database tests use separate test environment (`.env.test`)
- Tests are organized by module: `test/db/`, `test/fast_api/`, `test/kc_api_test.py`

### Environment Configuration

Environment variables are loaded from `.env.local` (development) or `.env.test` (testing):

Required variables:
- `DATABASE_URL`: PostgreSQL connection string
- `KEYCLOAK_URL`: Keycloak server URL
- `KEYCLOAK_REALM`: Keycloak realm name
- `KEYCLOAK_CLIENT_ID`: Client ID for authentication
- `KEYCLOAK_CLIENT_SECRET`: Client secret (optional for public clients)
- `CORS_ORIGINS`: Comma-separated list of allowed origins

TVS Integration variables:
- `TVS_API_URL`: Base URL for TVS cluster API (e.g., `http://node1.example.com:8090`)
- `TVS_SYNC_INTERVAL_SECONDS`: Scheduler loop interval in seconds (default: `30`)
- `TVS_RESULT_MAX_RETRIES`: Maximum result fetch retry attempts (default: `10`)
- `TVS_NODE_QUORUM_DESIRED`: Default desired node count for vote quorums (default: `5`)
- `TVS_NODE_QUORUM_MINIMUM`: Default minimum node count for vote quorums (default: `3`)
- `TVS_AUTH_SCHEME`: Authentication scheme for vote casting (e.g., `header$X-Voter-Id`)
- `ENABLE_TVS_SCHEDULER`: Enable/disable background scheduler (default: `true`, set to `false` for local dev without TVS)

Authorization variables:
- `VOTE_CREATE_MIN_POWER_LEVEL`: Minimum power level to create votes (default: `1`)
- `VOTE_PREEMPT_MIN_POWER_LEVEL`: Minimum power level to preempt votes (default: `50`)
- `VOTE_ADMIN_MIN_POWER_LEVEL`: Minimum power level for admin overrides (default: `50`)

### API Endpoints

The application has two sets of API endpoints:

**Health Check:**
- `GET /api/health`: Health check endpoint (no authentication required) - used by Docker and monitoring

**Primary API (spec-compliant, root-level `/votes`):**
- `GET /votes?status={active|future|past}`: Get votes filtered by time-based status
- `GET /votes/{vote_uuid}`: Get single vote by UUID
- `POST /votes`: Create a new vote (requires title, type, start_time, end_time, options)
- `POST /votes/{vote_uuid}/submit`: Submit a vote (format depends on vote type)
- `POST /votes/{vote_uuid}/action`: Perform action on vote (preempt/cancel/delete)

**Legacy API (backwards compatibility, under `/api/v1/votes`):**
- `POST /create`: Create a new vote with lifecycle
- `POST /{vote_id}/cancel`: Cancel an existing vote
- `POST /search/by-department`: Search votes by department and status
- `GET /search/by-creator/{creator_id}`: Get votes created by specific user
- `POST /search/by-month`: Get votes scheduled for a specific month

Static files (schemas) are served from `/static`.

See `API_SPEC.md` for detailed API documentation and `QUICK_START.md` for usage examples.

### TVS API Schema Compliance

**Schema Location**: `../../tvs/api-schemas/`

The TVS (Transaction Voting Service) API schemas define the canonical contract for the distributed voting system:

**Key Schema Files:**
- `vote-specification-schema.1.0.0.json`: Complete vote specification including node quorums, duration, and auth schemes
- `vote-schema.1.0.0.json`: Vote type definitions (same 4 types as this backend)
- `api-endpoints.schema.json`: Complete API endpoint reference
- `start-vote.schema.json`: POST /start_vote endpoint specification
- `cast-vote.schema.json`: POST /cast_vote/{uuid} endpoint specification
- `vote-results.schema.json`: GET /results/{uuid} endpoint specification
- `common-types.schema.json`: Shared type definitions

**TVS vs Current Backend:**

| TVS API | Current Backend | Notes |
|---------|----------------|-------|
| `/start_vote` | `POST /votes` | TVS includes node quorum config |
| `/cast_vote/{uuid}` | `POST /votes/{uuid}/submit` | Similar structure, different paths |
| `/results/{uuid}` | `GET /votes/{uuid}` (with results) | TVS separates vote info from results |
| `/cancel_vote/{uuid}` | `POST /votes/{uuid}/action` (action=cancel) | Different HTTP methods |
| `/preempt_vote/{uuid}` | `POST /votes/{uuid}/action` (action=preempt) | Different HTTP methods |
| `/votes/active` | `GET /votes?status=active` | Similar functionality |

**Authentication Differences:**
- **TVS**: Per-vote auth schemes (`header$`, `jwt_header$`, `jwt_well_known$`, `header_with_node_validation$`)
- **Current Backend**: Global Keycloak authentication

**Important**: When modifying vote-related code, ensure compatibility with TVS schemas. The backend should either:
1. Implement TVS API endpoints directly, or
2. Act as an adapter/bridge between simplified frontend API and TVS cluster API

## Important Notes

- All database queries in `src/db/queries.py` are async functions
- The app uses a singleton pattern for FastAPI app (`get_app()`) and database session (`get_session_local()`)
- Vote options and results are stored as JSONB for flexibility, allowing different structures per vote type
- The `run_alembic.py` script is the recommended way to run migrations as it properly sets up the environment
- Tests that need the API server must explicitly use the `api_server` fixture (it's not autouse)
- Vote submissions are tracked per-user in `vote_results.submissions`, allowing duplicate vote prevention
- Results aggregation happens when a vote is "preempted" (ended early) and populates `vote_results.aggregated`
- When working with new vote types or validation logic, modify both `src/vote_types.py` and `src/results_calculator.py`
- **TVS Schema Compliance**: The backend should interact with TVS API schemas at `../../tvs/api-schemas/`. When implementing new features, check if they need to align with TVS distributed voting system or remain as a simplified frontend-facing layer
- **TVS Scheduler**: The background scheduler runs automatically as an integrated background task within the FastAPI application. It starts with the app and stops gracefully on shutdown. No separate process needed.
- **Vote Lifecycle States**: Votes have both a VoteLifecycle status (`scheduled`, `open`, `closed`, `cancelled`) and a TVS sync status (`pending`, `started`, `urls_received`, `results_fetched`, `failed`). These track different aspects of the vote lifecycle
- **Standalone Scheduler**: The scheduler can still be run standalone if needed with `python -m src.tvs_scheduler`, but this is not necessary for normal operation
