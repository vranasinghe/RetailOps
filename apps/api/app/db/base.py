"""Shared ORM metadata."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Application tables. MLflow and Prefect keep their own databases."""
