"""Shared column-type helpers."""
from enum import Enum as PyEnum
from typing import Type

from sqlalchemy import Enum as SAEnum


def pg_enum(python_enum: Type[PyEnum], name: str) -> SAEnum:
    """A PG ENUM column bound to a Python enum.

    ``create_type=False`` because the enum types are created explicitly in
    migration 0001; ``values_callable`` stores the ``.value`` label, not the
    Python member name.
    """
    return SAEnum(
        python_enum,
        name=name,
        create_type=False,
        native_enum=True,
        values_callable=lambda e: [m.value for m in e],
    )
