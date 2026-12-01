from typing import Any, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

T = TypeVar("T")


def current_row(session: Session, model: type[T], **natural_key: Any) -> T | None:
    """The current version for a natural key, if there is one."""
    conditions = [getattr(model, name) == value for name, value in natural_key.items()]
    return session.scalar(select(model).where(*conditions, model.is_current))  # type: ignore[attr-defined]


def replace_current(
    session: Session,
    model: type[T],
    natural_key: dict[str, Any],
    values: dict[str, Any],
    created_by: str = "initial",
) -> T:
    """Write a new version for a natural key.

    The previous current row (if any) is kept as history with `is_current` turned off, and the
    new row gets the next version number.
    """
    previous = current_row(session, model, **natural_key)
    version = 1
    if previous is not None:
        previous.is_current = False  # type: ignore[attr-defined]
        version = previous.version + 1  # type: ignore[attr-defined]
        # Retire the old row first so the "one current row per key" index is never violated.
        session.flush()

    row = model(**natural_key, **values, version=version, is_current=True, created_by=created_by)
    session.add(row)
    session.flush()
    return row


def history(session: Session, model: type[T], **natural_key: Any) -> list[T]:
    """Every version for a natural key, oldest first."""
    conditions = [getattr(model, name) == value for name, value in natural_key.items()]
    return list(
        session.scalars(
            select(model).where(*conditions).order_by(model.version)  # type: ignore[attr-defined]
        )
    )
