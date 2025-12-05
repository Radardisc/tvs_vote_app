# Frontend Setup Guide

This backend can serve your React frontend alongside the API, allowing for a single deployment.

## Quick Start

### 1. Build Your React App

In your React project directory:
```bash
npm run build
# or
yarn build
```

This creates a `dist/` folder with optimized production files.

### 2. Copy Build Files to Backend

```bash
# From your React project root
cp -r dist/ /path/to/tvs_vote_backend_py/frontend-build/
```

### 3. Run the Backend

```bash
# The backend will automatically serve your React app
uvicorn src.main:app --reload
```

Visit http://localhost:8000 - you'll see your React app!

## Directory Structure

```
tvs_vote_backend_py/
├── src/
│   └── ...
├── frontend-build/          # Your React build files go here
│   ├── index.html
│   ├── assets/
│   │   ├── index-abc123.js
│   │   ├── index-def456.css
│   │   └── ...
│   └── ...
├── static/                  # Backend static files (schemas, etc.)
└── ...
```

## Configuration

### Custom Build Directory

Set the `FRONTEND_BUILD_DIR` environment variable:

```bash
# .env.local
FRONTEND_BUILD_DIR=/path/to/custom/build
```

### API Calls from React

Since the frontend is served from the same origin, use relative paths:

```typescript
// ✅ Good - relative path
const response = await fetch('/api/v1/votes?status=active');

// ❌ Don't do this in production
const response = await fetch('http://localhost:8000/api/v1/votes?status=active');
```

### Development vs Production

**Development (separate Vite dev server):**
- Run Vite dev server: `npm run dev` (port 5173 or 3000)
- Run backend: `uvicorn src.main:app --reload` (port 8000)
- Configure Vite proxy or use full URLs
- CORS enabled via `CORS_ORIGINS` env var

**Production (served together):**
- Build React app
- Copy to `frontend-build/`
- Run backend: `uvicorn src.main:app`
- Frontend and API on same origin
- CORS not needed for same-origin requests

## URL Structure

All routes are organized as follows:

```
/                           → React app (index.html)
/votes                      → React Router handles this
/login                      → React Router handles this
/any-frontend-route         → React Router handles this

/api/health                 → Backend health check
/api/v1/votes               → Backend API
/api/v1/votes/{uuid}        → Backend API
/static/schemas/...         → Backend static files

/assets/index-abc123.js     → React build assets
/assets/index-def456.css    → React build assets
```

## Automated Build Script

You can create a build script to automate this:

```bash
#!/bin/bash
# build-and-copy.sh

set -e

echo "Building React frontend..."
cd /path/to/react-app
npm run build

echo "Copying to backend..."
rm -rf /path/to/backend/frontend-build
cp -r dist/ /path/to/backend/frontend-build/

echo "Done! Start the backend with: uvicorn src.main:app"
```

## Deployment

For production deployment:

1. Build React app (CI/CD or manually)
2. Copy build files to `frontend-build/` in backend repo
3. Deploy FastAPI app (includes frontend)
4. Single service to manage

**Docker Example:**

```dockerfile
# Multi-stage build
FROM node:18 AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ ./src/
COPY static/ ./static/
COPY --from=frontend-builder /frontend/dist ./frontend-build/
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Troubleshooting

### Frontend not loading

Check logs when starting uvicorn:
```
INFO:     Serving React frontend from frontend-build
```

If you see a warning instead:
```
WARNING:  Frontend build directory not found: frontend-build
```

Make sure the `frontend-build/` directory exists and contains `index.html`.

### 404 on React routes

This is usually fine! The catch-all route serves `index.html` for all non-API paths, and React Router handles the routing on the client side.

### API routes not working

Make sure all API routes are under `/api/*`. The catch-all route is registered last and won't interfere with API endpoints.

## Notes

- The catch-all route is registered **after** all API routes, ensuring APIs take precedence
- Static assets are mounted at `/assets` for performance
- The setup gracefully degrades - if no frontend build exists, the API still works
- You can still use CORS for development when running Vite dev server separately
