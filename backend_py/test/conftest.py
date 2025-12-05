import pytest
import uvicorn
import multiprocessing
import time
import socket
import os
import uuid
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from alembic.config import Config
from alembic import command

# Load test environment BEFORE any test modules import db.models
# This ensures DEFAULT_SCHEMA is set correctly when models.py is imported
load_dotenv(".env.test")

TEST_PORT = 8222


class TestContext:
    """
    Singleton test context that handles one-time setup for all tests.
    Loads environment, creates database schema, manages web server, and provides helper methods.
    """
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not TestContext._initialized:
            # Import modules (dotenv already loaded at module level)
            from db.config import get_database_url
            from db.models import Base
            from db.database import get_session_local
            from fast_api.app import get_app, add_cors

            # Store imports for later use
            self._get_database_url = get_database_url
            self._Base = Base
            self._get_session_local = get_session_local
            self._get_app = get_app
            self._add_cors = add_cors

            # Setup database schema once
            self._setup_database()

            # Server process (started on demand)
            self._server_process = None
            self._server_started = False

            TestContext._initialized = True

    def _setup_database(self):
        """Create schema and tables once"""
        db_schema = os.getenv('DB_SCHEMA', 'public')
        db_url = self._get_database_url()
        engine = create_engine(db_url)

        if db_schema and db_schema != 'public':
            with engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {db_schema}"))
                conn.commit()

        # Create all tables in the configured schema
        self._Base.metadata.create_all(engine)
        engine.dispose()

    def get_db_session(self):
        """Get a new database session"""
        return self._get_session_local()

    def get_app(self):
        """Get the FastAPI app instance"""
        return self._get_app()

    def add_cors_to_app(self, app, origins):
        """Add CORS to app"""
        return self._add_cors(app, origins)

    def cleanup_database(self, session):
        """Clean up database for a session"""
        from db.models import Vote, VoteLifecycle

        try:
            session.rollback()
            # Delete votes first (child records)
            session.query(Vote).delete(synchronize_session=False)
            # Then delete lifecycles (parent records)
            session.query(VoteLifecycle).delete(synchronize_session=False)
            session.commit()
            session.expire_all()
        except Exception as e:
            # Log the error but don't fail the test
            print(f"Warning: Database cleanup failed: {e}")
            try:
                session.rollback()
            except:
                pass

    def start_server(self):
        """Start the web server on demand"""
        if self._server_started:
            return  # Already running

        if is_port_in_use(TEST_PORT):
            raise RuntimeError(f"Port {TEST_PORT} is already in use")

        self._server_process = multiprocessing.Process(target=run_app)
        self._server_process.start()

        # Wait for server to start
        retries = 5
        while retries > 0 and not is_port_in_use(TEST_PORT):
            time.sleep(1)
            retries -= 1

        if not is_port_in_use(TEST_PORT):
            raise RuntimeError("Server failed to start")

        self._server_started = True

    def stop_server(self):
        """Stop the web server"""
        if self._server_process is not None:
            self._server_process.terminate()
            self._server_process.join(timeout=5)
            if self._server_process.is_alive():
                self._server_process.kill()
                self._server_process.join()
            self._server_process = None
            self._server_started = False

    def cleanup(self):
        """Cleanup resources on exit"""
        self.stop_server()


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('localhost', port))
            return False
        except socket.error:
            return True


def run_app():
    ctx = TestContext()
    app = ctx.get_app()
    ctx.add_cors_to_app(app, ["*"])
    uvicorn.run(app, host="0.0.0.0", port=TEST_PORT)


@pytest.fixture(scope="session", autouse=True)
def test_context():
    """
    Session-scoped fixture that creates the singleton test context.
    This runs once for the entire test session and cleans up on exit.
    """
    ctx = TestContext()
    yield ctx
    # Cleanup when all tests are done
    ctx.cleanup()


@pytest.fixture(scope="function")
def db_session(test_context):
    """Provides a fresh database session for each test"""
    session = test_context.get_db_session()

    # Clean up any leftover data BEFORE the test runs
    test_context.cleanup_database(session)

    try:
        yield session
    finally:
        # Clean up all test data after each test
        test_context.cleanup_database(session)
        session.close()


@pytest.fixture(scope="session")
def api_server(test_context):
    """
    Fixture for tests that need the API server.
    Starts the server on first use and keeps it running for all tests.
    Server is stopped automatically when test_context is cleaned up.
    """
    test_context.start_server()
    yield f"http://localhost:{TEST_PORT}"
