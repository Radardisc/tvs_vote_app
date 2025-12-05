# db/initialize.py
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from .config import get_postgres_base_url, get_database_name
from alembic.config import Config
from alembic import command

def database_exists() -> bool:
    base_url = get_postgres_base_url()
    dbname = get_database_name()
    
    conn = psycopg2.connect(f"{base_url}/postgres")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
        return cursor.fetchone() is not None
    finally:
        cursor.close()
        conn.close()

def initialize_database():
    if not database_exists():
        base_url = get_postgres_base_url()
        dbname = get_database_name()
        
        conn = psycopg2.connect(f"{base_url}/postgres")
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        try:
            cursor.execute(f"CREATE DATABASE {dbname}")
        finally:
            cursor.close()
            conn.close()

    # Run Alembic migrations
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")