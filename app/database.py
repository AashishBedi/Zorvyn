#Explanation
"""
App starts
    ↓
create_engine() → opens connection to finance.db
    ↓
create_db_and_tables() → creates tables if missing
    ↓
Request comes in to an endpoint
    ↓
get_session() → opens a fresh session for that request
    ↓
Endpoint uses session to query/write data
    ↓
Session closes automatically
    ↓
Response sent back
"""

from sqlmodel import SQLModel, create_engine, Session
from app.core.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},  
)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session
