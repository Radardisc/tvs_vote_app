

import pytest
from db.config import get_postgres_base_url
from dotenv import load_dotenv

from db.initialize import initialize_database


def test_setup():
    load_dotenv(".env.test")
    db_url = get_postgres_base_url()
    print(db_url)

@pytest.mark.skip("Use to make database if required")
def test_create_database():
    load_dotenv(".env.test", override=True)
    initialize_database()