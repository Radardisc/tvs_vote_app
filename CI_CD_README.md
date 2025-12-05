# CI/CD Setup Guide

This project includes comprehensive CI/CD automation for building, testing, and deploying the TVS Vote App.

## Overview

The CI/CD setup includes:
- ✅ **Automated testing** for both Python backend and React frontend
- ✅ **Production builds** with optimized Docker images
- ✅ **Multi-stage Docker** for efficient container builds
- ✅ **GitHub Actions** workflow for continuous integration
- ✅ **Standalone CI script** for local testing

---

## Quick Start

### Local Build & Test

```bash
# Run the complete CI/CD pipeline locally
./ci.sh
```

This script will:
1. ✓ Test Python backend
2. ✓ Test React frontend
3. ✓ Build React for production
4. ✓ Copy build to backend serving directory

### Docker Build

```bash
# Build Docker image
docker build -t tvs-vote-app .

# Run with Docker Compose
docker-compose -f docker-compose.prod.yml up
```

---

## File Structure

```
.
├── ci.sh                      # Standalone CI/CD script
├── Dockerfile                 # Multi-stage Docker build
├── .dockerignore              # Docker build exclusions
├── docker-compose.prod.yml    # Production deployment
├── .github/workflows/ci.yml   # GitHub Actions workflow
└── CI_CD_README.md           # This file
```

---

## CI Script (`ci.sh`)

### Usage

```bash
# Make executable (first time only)
chmod +x ci.sh

# Run full pipeline
./ci.sh
```

### What it does

1. **Backend Testing**
   - Creates/activates Python virtual environment
   - Installs dependencies from `requirements.txt`
   - Installs test dependencies (pytest, pytest-asyncio, etc.)
   - Runs pytest with coverage

2. **Frontend Testing**
   - Installs Node.js dependencies
   - Runs tests (if configured)
   - Builds production bundle with Vite

3. **Deployment Preparation**
   - Copies React build to `backend_py/frontend-build/`
   - Validates build artifacts

### Environment Variables

```bash
# Use specific Python version
PYTHON=python3.11 ./ci.sh

# Skip tests
SKIP_TESTS=true ./ci.sh
```

---

## Dockerfile

### Multi-Stage Build

The Dockerfile uses a 3-stage build process for optimization:

#### Stage 1: Frontend Builder
```dockerfile
FROM node:20-alpine AS frontend-builder
# Builds React app
# Output: /build/build/
```

#### Stage 2: Backend Builder
```dockerfile
FROM python:3.11-slim AS backend-builder
# Installs Python dependencies
```

#### Stage 3: Production Image
```dockerfile
FROM python:3.11-slim
# Combines frontend + backend
# Size: ~400MB (optimized)
```

### Build Arguments

```bash
# Build with custom arguments
docker build \
  --build-arg PYTHON_VERSION=3.11 \
  --build-arg NODE_VERSION=20 \
  -t tvs-vote-app .
```

### Running the Container

```bash
# Run with environment variables
docker run -d \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host/db \
  -e KEYCLOAK_URL=http://keycloak:8080 \
  -e KEYCLOAK_REALM=tfs_user \
  -e KEYCLOAK_CLIENT_ID=tfs_user_web_app \
  tvs-vote-app
```

---

## Docker Compose

### Production Deployment

```bash
# Start all services
docker-compose -f docker-compose.prod.yml up -d

# View logs
docker-compose -f docker-compose.prod.yml logs -f

# Stop services
docker-compose -f docker-compose.prod.yml down
```

### Environment Configuration

Create `.env` file:

```env
# Database
POSTGRES_USER=vote_user
POSTGRES_PASSWORD=vote_password
POSTGRES_DB=vote_db

# Keycloak
KEYCLOAK_URL=http://localhost:8080
KEYCLOAK_REALM=tfs_user
KEYCLOAK_CLIENT_ID=tfs_user_web_app

# TVS Integration
TVS_API_URL=http://tvs-node:8090
ENABLE_TVS_SCHEDULER=true

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:8000
```

### Services

- **postgres**: PostgreSQL 15 database
- **app**: Combined frontend + backend application

---

## GitHub Actions

### Workflow Triggers

The CI workflow runs on:
- Push to `main` or `develop` branches
- Pull requests to `main` or `develop`

### Jobs

1. **backend-test**
   - Sets up Python 3.11
   - Starts PostgreSQL service
   - Runs database migrations
   - Executes pytest with coverage
   - Uploads coverage to Codecov

2. **frontend-test**
   - Sets up Node.js 20
   - Installs dependencies
   - Runs tests
   - Builds production bundle
   - Uploads build artifacts

3. **docker-build**
   - Builds Docker image
   - Tests container startup
   - Uses build cache for speed

4. **lint**
   - Runs code quality checks
   - Python: ruff, black, isort
   - Continues on errors (non-blocking)

### Status Badges

Add to your README.md:

```markdown
![CI/CD](https://github.com/your-org/tvs-vote-app/workflows/CI%2FCD%20Pipeline/badge.svg)
```

---

## Local Development

### Backend Only

```bash
cd backend_py
source venv/bin/activate
uvicorn src.main:app --reload
```

### Frontend Only

```bash
cd frontend_react
npm run dev
```

### Full Stack (Docker)

```bash
docker-compose -f docker-compose.prod.yml up
```

---

## Testing

### Run Backend Tests

```bash
cd backend_py
source venv/bin/activate
pytest test/ -v
```

### Run Frontend Tests

```bash
cd frontend_react
npm test
```

### Run All Tests

```bash
./ci.sh
```

---

## Deployment

### Manual Deployment

```bash
# 1. Run CI pipeline
./ci.sh

# 2. Build Docker image
docker build -t tvs-vote-app:v1.0.0 .

# 3. Push to registry
docker tag tvs-vote-app:v1.0.0 your-registry.com/tvs-vote-app:v1.0.0
docker push your-registry.com/tvs-vote-app:v1.0.0

# 4. Deploy
docker pull your-registry.com/tvs-vote-app:v1.0.0
docker-compose -f docker-compose.prod.yml up -d
```

### Automated Deployment

GitHub Actions can be extended with deployment steps:

```yaml
- name: Deploy to Production
  if: github.ref == 'refs/heads/main'
  run: |
    # Add your deployment commands here
    docker push your-registry.com/tvs-vote-app:latest
```

---

## Troubleshooting

### CI Script Fails

```bash
# Check Python version
python3 --version

# Check Node.js version
node --version

# Verify virtual environment
ls backend_py/venv

# Check test directory
ls backend_py/test
```

### Docker Build Fails

```bash
# Build with no cache
docker build --no-cache -t tvs-vote-app .

# Check disk space
df -h

# View build logs
docker build -t tvs-vote-app . 2>&1 | tee build.log
```

### Frontend Not Serving

```bash
# Check build directory
ls backend_py/frontend-build/

# Verify index.html exists
cat backend_py/frontend-build/index.html

# Check backend logs
docker logs tvs-vote-app
```

---

## Performance Optimization

### Docker Image Size

Current: ~400MB

To reduce further:
- Use Alpine-based Python images
- Remove development dependencies
- Use multi-stage builds (already implemented)

### Build Speed

- GitHub Actions caching: Enabled
- Docker layer caching: Enabled
- npm ci vs npm install: Using `ci` for faster, reproducible builds

---

## Security

### Best Practices

✅ Non-root user in Docker container
✅ Minimal base images
✅ No secrets in Dockerfile
✅ Environment variables for configuration
✅ Health checks configured
✅ .dockerignore excludes sensitive files

### Scanning

```bash
# Scan Docker image for vulnerabilities
docker scan tvs-vote-app

# Or use Trivy
trivy image tvs-vote-app
```

---

## Next Steps

1. **Add More Tests**
   - Increase test coverage
   - Add integration tests
   - Add E2E tests with Playwright/Cypress

2. **Enhance CI/CD**
   - Add automated deployment
   - Implement blue-green deployment
   - Add performance testing

3. **Monitoring**
   - Add application metrics
   - Set up logging aggregation
   - Configure alerts

---

## Support

For issues or questions:
- Check logs: `docker-compose logs -f`
- Run CI locally: `./ci.sh`
- GitHub Actions: Check workflow runs
