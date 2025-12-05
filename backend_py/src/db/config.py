from dotenv import load_dotenv
import os

def get_postgres_base_url():

    database_url = get_database_url()

    """Returns the base URL without the database name, used for database creation"""
    # Split URL into components
    # Example: postgresql://user:password@localhost:5432/dbname
    parts = database_url.split('/')
    return '/'.join(parts[:-1])  # Remove the database name

def get_database_name():
    """Extract database name from URL"""
    return get_database_url().split('/')[-1]


def get_database_url() -> str:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    return database_url
