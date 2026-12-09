from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

#SQLALCHEMY IS THE TRANSLATOR BETWEEN PYTHON AND POSTGRESQL. IT ALLOWS US TO TALK TO THE DATABASE USING PYTHON CODE INSTEAD OF SQL QUERIES.

engine = create_engine(settings.DATABASE_URL, echo=True)  # Engine is the phone line  that connects python to postgresql
Sessionlocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) #SessionLocal is the phonecall that allows us to talk to the database

class Base(DeclarativeBase):
    pass
class TenantBase(DeclarativeBase):
    pass

def get_db():
    db = Sessionlocal()  # Create a new session (phone call) to the database
    try:
        yield db  #Hands the phone call to the route that needs to talk to the database
    finally:
        db.close()  # Close the session (hang up the phone call) after the route is done