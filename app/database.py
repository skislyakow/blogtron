import os

from databases import Database
from dotenv import load_dotenv
from sqlalchemy import MetaData, create_engine

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./blog.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

metadata = MetaData()

database = Database(DATABASE_URL)


def create_db_tables():
    metadata.create_all(engine)
