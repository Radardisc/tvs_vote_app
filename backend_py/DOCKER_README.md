# Docker Setup for TVS Vote Backend

Quick reference for running the backend in Docker.

## TL;DR

**Mac/Windows:**
```bash
docker build -t tvs-vote-backend .
docker run -d --name tvs-vote-backend -p 8000:8000 --env-file .env.docker tvs-vote-backend
```

**Linux:**
```bash
docker build -t tvs-vote-backend .
docker run -d --name tvs-vote-backend -p 8000:8000 --env-file .env.docker.linux tvs-vote-backend
```

Access: http://localhost:8000

## Why Different Env Files?

Docker containers can't access `localhost` on the host machine. Different platforms require different hostnames:

- **Mac/Windows**: Use `host.docker.internal` → `.env.docker`
- **Linux**: Use `172.17.0.1` → `.env.docker.linux`
- **Linux (host network)**: Use `localhost` → `.env.local` + `--network host`

## Files

| File | Purpose |
|------|---------|
| `Dockerfile` | Image definition |
| `.dockerignore` | Files to exclude from image |
| `.env.docker` | Config for Mac/Windows |
| `.env.docker.linux` | Config for Linux |
| `requirements.txt` | Python dependencies |

## Documentation

- **[DOCKER_QUICKSTART.md](DOCKER_QUICKSTART.md)** - Getting started guide
- **[DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md)** - Comprehensive deployment guide
- **[TVS_FAILURE_HANDLING.md](TVS_FAILURE_HANDLING.md)** - How the app handles TVS downtime

## Quick Commands

```bash
# Build
docker build -t tvs-vote-backend .

# Run (Mac/Windows)
docker run -d --name tvs-vote-backend -p 8000:8000 --env-file .env.docker tvs-vote-backend

# View logs
docker logs -f tvs-vote-backend

# Run migrations
docker exec tvs-vote-backend python run_alembic.py --env .env.docker --command upgrade head

# Run tests
docker exec tvs-vote-backend pytest -v

# Shell access
docker exec -it tvs-vote-backend bash

# Stop and remove
docker stop tvs-vote-backend && docker rm tvs-vote-backend
```

## Prerequisites

Before running in Docker, ensure you have:

1. **PostgreSQL database** running on your host
2. **TVS cluster** accessible (optional, will gracefully degrade)
3. **Keycloak** running for authentication (optional)
4. Environment file configured with correct credentials

## Configuration

Edit `.env.docker` (Mac/Windows) or `.env.docker.linux` (Linux) to update:

- Database credentials (`DATABASE_URL`)
- Keycloak settings
- TVS cluster URL
- Authorization power levels

## Troubleshooting

**"Can't connect to database"**
- Verify database is running: `psql -U tvs_vote_app_py -d tvs_vote_app_py`
- Check hostname in env file matches your platform
- For Linux: Ensure firewall allows Docker bridge (172.17.0.1)

**"Port 8000 already in use"**
```bash
docker run -d --name tvs-vote-backend -p 8001:8000 --env-file .env.docker tvs-vote-backend
```

**"host.docker.internal not working on Linux"**
- Use `.env.docker.linux` instead
- Or use `--add-host=host.docker.internal:host-gateway`

## Production

For production deployment, see [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for:
- Multi-stage builds
- Resource limits
- Health checks
- Kubernetes/Docker Swarm configuration
- Security best practices
