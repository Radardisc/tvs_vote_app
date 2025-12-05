"""
Main entry point for the FastAPI application.

To run the server:
    uvicorn src.main:app --reload

Or with a specific environment file:
    ENV_FILE=.env.local uvicorn src.main:app --reload
"""

import sys
from pathlib import Path

# Add src directory to Python path
src_dir = Path(__file__).parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

# Import the app from fast_api.app
from fast_api.app import app
from fast_api.auth import get_current_user

# Export app and dependencies for uvicorn and other modules
__all__ = ['app', 'get_current_user']