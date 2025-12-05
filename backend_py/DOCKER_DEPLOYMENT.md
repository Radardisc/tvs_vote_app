# Docker Deployment Guide

This guide explains how to build and run the TVS Vote Backend using Docker.

## Quick Start

```bash
# Build the image
docker build -t tvs-vote-backend .

# Run the container
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.local \
  tvs-vote-backend

# View logs
docker logs -f tvs-vote-backend
```

The application will be available at `http://localhost:8000`

## Configuration

### Environment Variables

Configure the application by editing `.env.docker` or setting environment variables:

**Database:**
- `DATABASE_URL` - PostgreSQL connection string
- `DB_SCHEMA` - Database schema (default: `public`)

**Keycloak Authentication:**
- `KEYCLOAK_URL` - Keycloak server URL
- `KEYCLOAK_REALM` - Keycloak realm name
- `KEYCLOAK_CLIENT_ID` - Client ID for authentication
- `KEYCLOAK_CLIENT_SECRET` - Client secret (if confidential client)

**TVS Integration:**
- `TVS_API_URL` - TVS cluster base URL
- `TVS_SYNC_INTERVAL_SECONDS` - Scheduler interval (default: 30)
- `TVS_RESULT_MAX_RETRIES` - Max result fetch attempts (default: 10)
- `TVS_REQUEST_TIMEOUT` - HTTP timeout in seconds (default: 30.0)
- `TVS_NODE_QUORUM_DESIRED` - Desired node quorum (default: 5)
- `TVS_NODE_QUORUM_MINIMUM` - Minimum node quorum (default: 3)
- `TVS_AUTH_SCHEME` - Authentication scheme (default: `header$X-Voter-Id`)

**Authorization:**
- `VOTE_CREATE_MIN_POWER_LEVEL` - Min power to create votes (default: 1)
- `VOTE_PREEMPT_MIN_POWER_LEVEL` - Min power to preempt (default: 50)
- `VOTE_ADMIN_MIN_POWER_LEVEL` - Min power for admin actions (default: 50)

**CORS:**
- `CORS_ORIGINS` - Comma-separated list of allowed origins

## Common Docker Commands

### Container Management

```bash
# View logs
docker logs -f tvs-vote-backend

# Access container shell
docker exec -it tvs-vote-backend bash

# Restart container
docker restart tvs-vote-backend

# Stop and remove
docker stop tvs-vote-backend
docker rm tvs-vote-backend
```

### Running Commands Inside Container

```bash
# Run migrations
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command upgrade head

# Run tests
docker exec tvs-vote-backend pytest -v

# Python shell
docker exec -it tvs-vote-backend python
```

### Connecting to External Services

The container needs to access your PostgreSQL database and TVS cluster. Configure DATABASE_URL appropriately:

**For Mac/Windows (Docker Desktop):**
```bash
DATABASE_URL=postgresql://user:password@host.docker.internal:5432/dbname
```

**For Linux:**
```bash
# Use host IP (Docker bridge gateway)
DATABASE_URL=postgresql://user:password@172.17.0.1:5432/dbname

# Or create a Docker network
docker network create tvs-network
# Run database and app on same network
```

## Database Migrations

Run migrations inside the container:

```bash
# Upgrade to latest
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command upgrade head

# Create new migration
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command revision --message "description"

# Downgrade one revision
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command downgrade -1

# View migration history
docker exec tvs-vote-backend python run_alembic.py --env .env.local --command history
```

## Production Deployment

### 1. Multi-stage Build

For smaller production images, create a multi-stage Dockerfile:

```dockerfile
# Build stage
FROM python:3.11-slim as builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Runtime stage
FROM python:3.11-slim

WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY . .

ENV PATH=/root/.local/bin:$PATH
EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 2. Production Configuration

Create `.env.production`:

```bash
# Use production database
DATABASE_URL=postgresql://user:password@prod-db:5432/dbname

# Disable debug/reload
UVICORN_RELOAD=false

# Production Keycloak
KEYCLOAK_URL=https://auth.yourdomain.com

# Production TVS cluster
TVS_API_URL=https://tvs.yourdomain.com

# Increase timeouts for production
TVS_REQUEST_TIMEOUT=60.0
TVS_RESULT_MAX_RETRIES=20
```

### 3. Run production container

```bash
docker run -d \
  --name tvs-vote-backend \
  -p 8000:8000 \
  --env-file .env.production \
  --restart unless-stopped \
  tvs-vote-backend
```

### 4. Use with orchestration

**Kubernetes:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tvs-vote-backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: tvs-vote-backend
  template:
    metadata:
      labels:
        app: tvs-vote-backend
    spec:
      containers:
      - name: app
        image: tvs-vote-backend:latest
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: tvs-vote-config
        - secretRef:
            name: tvs-vote-secrets
        livenessProbe:
          httpGet:
            path: /votes?status=active
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /votes?status=active
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

**Docker Swarm:**
```yaml
version: '3.8'
services:
  app:
    image: tvs-vote-backend:latest
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
    ports:
      - "8000:8000"
    env_file:
      - .env.production
    networks:
      - tvs_network
```

## Health Checks

The Docker image includes a health check that runs every 30 seconds:

```bash
# Check container health status
docker inspect --format='{{.State.Health.Status}}' tvs-vote-backend

# View health check logs
docker inspect --format='{{range .State.Health.Log}}{{.Output}}{{end}}' tvs-vote-backend
```

## Troubleshooting

### Container won't start

```bash
# Check logs
docker logs tvs-vote-backend

# Common issues:
# - Database not accessible: Check DATABASE_URL
# - Migration failed: Run migrations manually
# - Port already in use: Use different port (-p 8001:8000)
```

### Database connection issues

```bash
# Test database connectivity from container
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

# For Mac/Windows: use host.docker.internal in DATABASE_URL
# For Linux: use 172.17.0.1 or create Docker network
```

### Permission issues

```bash
# Fix file permissions on host
sudo chown -R $(id -u):$(id -g) .

# Run container as root (not recommended)
docker exec --user root tvs-vote-backend bash
```

### View logs

```bash
# Follow logs
docker logs -f tvs-vote-backend

# Last 100 lines
docker logs --tail=100 tvs-vote-backend

# Save logs to file
docker logs tvs-vote-backend > app.log 2>&1
```

## Development Workflow

### 1. Hot reload for development

Mount source code as volume for live updates:

```bash
docker run -d \
  --name tvs-vote-backend-dev \
  -p 8000:8000 \
  --env-file .env.local \
  -v $(pwd)/src:/app/src \
  tvs-vote-backend \
  uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Running tests in Docker

```bash
# Run all tests
docker exec tvs-vote-backend pytest

# Run specific test file
docker exec tvs-vote-backend pytest test/fast_api/test_spec_vote_authorization.py

# Run with coverage
docker exec tvs-vote-backend pytest --cov=src --cov-report=html
```

### 3. Interactive Python shell

```bash
# Python REPL
docker exec -it tvs-vote-backend python

# Install and use IPython
docker exec tvs-vote-backend pip install ipython
docker exec -it tvs-vote-backend ipython
```

## Cleaning Up

```bash
# Stop and remove container
docker stop tvs-vote-backend
docker rm tvs-vote-backend

# Remove image
docker rmi tvs-vote-backend

# Remove all unused Docker resources
docker system prune -a --volumes
```

## Best Practices

1. **Use secrets management** - Don't commit `.env.production` with real credentials. Use Docker secrets or Kubernetes secrets.
2. **Set resource limits** - Use `--memory` and `--cpus` flags to prevent resource exhaustion
3. **Enable monitoring** - Use tools like Prometheus, Grafana for observability
4. **Backup database regularly** - Automate backups with cron jobs or managed services
5. **Use tagged images** - Version your Docker images: `tvs-vote-backend:v1.0.0`
6. **Review logs** - Set up log aggregation (ELK, CloudWatch, Loki)
7. **Security scanning** - Scan images for vulnerabilities with tools like Trivy or Snyk
8. **Non-root user** - The Dockerfile already runs as non-root for security
9. **Health checks** - The image includes health checks; monitor them
10. **Update base images** - Regularly rebuild with updated Python base images

## References

- [Docker Documentation](https://docs.docker.com/)
- [FastAPI in Containers](https://fastapi.tiangolo.com/deployment/docker/)
- [Docker Security Best Practices](https://docs.docker.com/develop/security-best-practices/)
- [Twelve-Factor App](https://12factor.net/)
