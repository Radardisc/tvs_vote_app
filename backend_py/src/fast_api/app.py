from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import asyncio
import logging
import os
from dotenv import load_dotenv

from fast_api import vote_api, config_api, user_api

logger = logging.getLogger(__name__)

# Load environment
env_file = os.getenv('ENV_FILE', '.env.local')
load_dotenv(env_file)

__app = None
__scheduler_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI app.
    Starts the TVS scheduler on startup and stops it on shutdown.
    """
    global __scheduler_task

    # Check if scheduler should be enabled
    enable_scheduler = os.getenv('ENABLE_TVS_SCHEDULER', 'true').lower() == 'true'

    scheduler = None
    if enable_scheduler:
        # Startup: Start the TVS scheduler
        logger.info("Starting TVS scheduler as background task")

        try:
            from tvs_scheduler import TVSScheduler, TVSSchedulerConfig
            from tvs_client import get_tvs_client

            config = TVSSchedulerConfig()
            tvs_client = get_tvs_client()
            scheduler = TVSScheduler(config, tvs_client)

            # Start scheduler in background
            __scheduler_task = asyncio.create_task(scheduler.run())
            logger.info("TVS scheduler started successfully")

        except Exception as e:
            logger.error(f"Failed to start TVS scheduler: {e}", exc_info=True)
            logger.warning("Application will continue without TVS scheduler")
    else:
        logger.info("TVS scheduler disabled via ENABLE_TVS_SCHEDULER environment variable")

    yield

    # Shutdown: Stop the TVS scheduler
    logger.info("Stopping TVS scheduler")
    if __scheduler_task and scheduler:
        try:
            scheduler.stop()
            __scheduler_task.cancel()
            try:
                await __scheduler_task
            except asyncio.CancelledError:
                pass
            logger.info("TVS scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}", exc_info=True)

    # Close TVS client
    try:
        from tvs_client import close_tvs_client
        await close_tvs_client()
    except Exception as e:
        logger.error(f"Error closing TVS client: {e}", exc_info=True)


def get_app():

    global __app

    if __app is None:
        __app = FastAPI(lifespan=lifespan)

        # Set up CORS with origins from environment (must be before routes)
        cors_origins_str = os.getenv('CORS_ORIGINS', 'http://localhost:3000')
        cors_origins = [origin.strip() for origin in cors_origins_str.split(',')]
        add_cors(__app, cors_origins)

        # Health check endpoint (no authentication required)
        @__app.get("/api/health")
        async def health_check():
            """
            Health check endpoint - no authentication required.
            Used by Docker healthcheck and monitoring systems.
            """
            return {"status": "healthy", "service": "tvs-vote-backend"}

        # Include unified configuration API (for frontend)
        __app.include_router(config_api.router, prefix="/api")

        # Include user management API (for group management, etc.)
        __app.include_router(user_api.router)

        # Include unified vote API routes (spec-compliant + legacy)
        # These must be registered BEFORE static files to take precedence
        __app.include_router(vote_api.router, prefix="/api/v1")

        # Serve backend static files (schemas, etc.)
        add_backend_static(__app)

        # Serve React frontend and handle client-side routing
        add_frontend_static(__app)

    return __app


def add_backend_static(app: FastAPI):
    """
    Serve backend static files (schemas, docs, etc.) at /static.
    """
    STATIC_DIR = Path("static")
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
        logger.info(f"Serving backend static files from {STATIC_DIR}")
    else:
        logger.warning(f"Backend static directory not found: {STATIC_DIR}")


def add_frontend_static(app: FastAPI):
    """
    Serve React frontend and handle client-side routing.

    The React build files should be in 'frontend-build/' directory.
    This directory should contain index.html and the built assets.

    Environment variable FRONTEND_BUILD_DIR can override the default location.
    """
    frontend_dir = Path(os.getenv('FRONTEND_BUILD_DIR', 'frontend-build'))

    if not frontend_dir.exists():
        logger.warning(
            f"Frontend build directory not found: {frontend_dir}\n"
            f"To serve the React frontend:\n"
            f"  1. Build your React app (npm run build)\n"
            f"  2. Copy the dist/ folder to {frontend_dir}\n"
            f"  3. Or set FRONTEND_BUILD_DIR environment variable"
        )
        return

    index_html = frontend_dir / "index.html"
    if not index_html.exists():
        logger.warning(f"index.html not found in {frontend_dir}")
        return

    # Mount static assets (JS, CSS, images, etc.)
    # These are typically in /assets or similar subdirectories
    assets_dir = frontend_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    # Catch-all route for React Router (client-side routing)
    # This MUST be registered last, after all API routes
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """
        Serve React app for all non-API routes.
        This allows React Router to handle client-side routing.
        """
        # If a static file exists at this path, serve it
        file_path = frontend_dir / full_path
        if file_path.is_file():
            return FileResponse(file_path)

        # Otherwise, serve index.html (for React Router)
        return FileResponse(index_html)

    logger.info(f"Serving React frontend from {frontend_dir}")


def add_cors(app: FastAPI, cors_origins):
    """
    Add CORS middleware to allow cross-origin requests.

    In production with frontend served from same origin, you may want to
    disable CORS or restrict origins more tightly.
    """
    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"]
    )


# Create the app instance for uvicorn
app = get_app()
