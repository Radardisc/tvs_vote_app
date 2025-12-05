# db/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

from db.config import get_database_url

__SessionLocal = None

def create_session_local():

    global __SessionLocal


    # Create engine instance
    engine = create_engine(get_database_url())

    # Create session factory
    __SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)



Base = declarative_base()

def get_session_local():
    if __SessionLocal is None:
        create_session_local()
        return __SessionLocal()
    
    return __SessionLocal()
    

# Dependency to get database session
def get_db():
   db = get_session_local()
   try:
       yield db
   finally:
       db.close()