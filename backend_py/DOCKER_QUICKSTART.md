# Docker Quick Start

Get the TVS Vote Backend running in Docker.

## Prerequisites

- Docker installed ([Get Docker](https://docs.docker.com/get-docker/))
- PostgreSQL database available (local or remote)
- TVS cluster available (or will gracefully degrade)

## Quick Start

### 0. Test Connectivity (Optional but Recommended)

Before building, test if Docker can reach your host services:

```bash
./test_docker_connectivity.sh
```

This script will:
- Detect your platform (Mac/Windows/Linux)
- Check if PostgreSQL is accessible
- Verify Docker can resolve the host
- Show the correct env file to use

### 1. Build the Docker Image

```bash
# Build the image
docker build -t tvs-vote-backend .
```

### 2. Run the Container

**For Mac/Windows (Docker Desktop):**
```bash
# Use .env.docker (uses host.docker.internal)
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.docker \
  tvs-vote-backend

# View logs
docker logs -f tvs-vote-backend
```

**For Linux (Option 1 - Bridge network):**
```bash
# Use .env.docker.linux (uses 172.17.0.1)
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.docker.linux \
  tvs-vote-backend
```

**For Linux (Option 2 - Host network):**
```bash
# Use .env.local (can use localhost)
docker run -d \
  --name tvs-vote-backend \
  --network host \
  --env-file .env.local \
  tvs-vote-backend

# Note: With --network host, container uses port 8000 directly
# No need for -p flag
```

**For Linux (Option 3 - Add host mapping):**
```bash
# Add host.docker.internal manually
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --add-host=host.docker.internal:host-gateway \
  --env-file .env.docker \
  tvs-vote-backend
```

## What You Need

- **PostgreSQL Database** - Running on your host machine
- **Environment Configuration** - Use the appropriate env file:
  - `.env.docker` - For Mac/Windows
  - `.env.docker.linux` - For Linux (bridge network)
  - `.env.local` - For Linux (host network)

## Access the Application

- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Database: localhost:5432

## Configuration

### Understanding Docker Host Access

When running in Docker, the container can't access `localhost` on your host machine. You need to use special hostnames:

| Platform | Hostname | File to Use |
|----------|----------|-------------|
| **Mac/Windows** | `host.docker.internal` | `.env.docker` |
| **Linux** | `172.17.0.1` | `.env.docker.linux` |
| **Linux (host network)** | `localhost` | `.env.local` |

### Environment Files Provided

**`.env.docker`** - For Mac/Windows Docker Desktop
```bash
DATABASE_URL=postgresql://tvs_vote_app_py:tvs_vote_app_py_password@host.docker.internal:5432/tvs_vote_app_py
KEYCLOAK_URL=http://host.docker.internal:8080
TVS_API_URL=http://host.docker.internal:8090
```

**`.env.docker.linux`** - For Linux (bridge network)
```bash
DATABASE_URL=postgresql://tvs_vote_app_py:tvs_vote_app_py_password@172.17.0.1:5432/tvs_vote_app_py
KEYCLOAK_URL=http://172.17.0.1:8080
TVS_API_URL=http://172.17.0.1:8090
```

**`.env.local`** - For Linux (host network) or local development
```bash
DATABASE_URL=postgresql://tvs_vote_app_py:tvs_vote_app_py_password@localhost:5432/tvs_vote_app_py
KEYCLOAK_URL=http://localhost:8080
TVS_API_URL=http://localhost:8090
```

### Customizing Configuration

Edit the appropriate env file and update these values to match your setup:
- Database credentials
- Keycloak client secret
- TVS cluster URL
- Authorization power levels

### Using Docker Networks

If your database is also in Docker:

```bash
# Create a network
docker network create tvs-network

# Run your database on that network
docker run -d --name postgres --network tvs-network postgres:15

# Run the app on the same network
docker run -d \
  --name tvs-vote-backend \
  --network tvs-network \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:password@postgres:5432/dbname \
  tvs-vote-backend
```

## Common Commands

### View Logs
```bash
docker logs -f tvs-vote-backend

# Last 100 lines
docker logs --tail=100 tvs-vote-backend
```

### Run Migrations
```bash
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command upgrade head
```

### Run Tests
```bash
docker exec tvs-vote-backend pytest -v
```

### Access Container Shell
```bash
docker exec -it tvs-vote-backend bash
```

### Restart Container
```bash
docker restart tvs-vote-backend
```

### Stop and Remove
```bash
docker stop tvs-vote-backend
docker rm tvs-vote-backend
```

## Testing the API

### Without authentication (requires mocking)

```bash
# Get votes
curl http://localhost:8000/votes?status=active

# Create a vote (requires auth token)
curl -X POST http://localhost:8000/votes \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Vote",
    "type": "single_choice",
    "start_time": "2025-11-13T12:00:00Z",
    "end_time": "2025-11-13T13:00:00Z",
    "options": {"options": ["Option 1", "Option 2", "Option 3"]}
  }'
```

## Troubleshooting

### Port already in use
```bash
# Use a different port
docker run -d \
  --name tvs-vote-backend \
  -p 8001:8000 \
  --env-file .env.local \
  tvs-vote-backend
```

### Database connection failed
```bash
# Check if database is accessible from Docker
docker exec tvs-vote-backend python -c "
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv
load_dotenv('.env.local')
engine = create_engine(os.getenv('DATABASE_URL'))
with engine.connect() as conn:
    result = conn.execute('SELECT 1')
    print('Database connection successful!')
"

# For Mac/Windows: use host.docker.internal
# For Linux: use 172.17.0.1 or docker network
```

### Migration issues
```bash
# Run migrations manually
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command upgrade head

# Check current migration status
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command current
```

### Start fresh
```bash
# Remove container and image
docker stop tvs-vote-backend
docker rm tvs-vote-backend
docker rmi tvs-vote-backend

# Rebuild and run
docker build -t tvs-vote-backend .
docker run -d --name tvs-vote-backend -p 8000:8000 --env-file .env.local tvs-vote-backend
```

## Development Mode

For development with hot reload, mount source code as volume:

```bash
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.local \
  -v $(pwd)/src:/app/src \
  tvs-vote-backend \
  uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

## Production Deployment

For production:

1. Create `.env.production` with production credentials
2. Don't mount source code as volume
3. Use production-ready command (no --reload)
4. Consider resource limits and restart policies

```bash
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.production \
  --restart unless-stopped \
  --memory="512m" \
  --cpus="1.0" \
  tvs-vote-backend
```

See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for detailed production setup including Kubernetes and Docker Swarm.

## Next Steps

- Read [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for comprehensive documentation
- See [API_SPEC.md](API_SPEC.md) for API documentation (if available)
- See [QUICK_START.md](QUICK_START.md) for usage examples (if available)
- See [TVS_FAILURE_HANDLING.md](TVS_FAILURE_HANDLING.md) for resilience information

## Additional Docker Commands

```bash
# Check container health
docker inspect --format='{{.State.Health.Status}}' tvs-vote-backend

# View resource usage
docker stats tvs-vote-backend

# Copy files into container
docker cp file.txt tvs-vote-backend:/app/

# Export container logs
docker logs tvs-vote-backend > logs.txt
```
