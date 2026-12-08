"""Declarative base for all ORM models. Alembic reads `Base.metadata` to generate migrations."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
