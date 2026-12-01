from datetime import UTC, datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Versioned:
    """Columns for tables that keep older versions of a result.

    A result is identified by its natural key (for example patient + symptom name). Each new
    result for the same key gets the next `version` and becomes the only `is_current` row; the
    earlier rows stay in the table as history. Each model adds a partial unique index so at
    most one row per natural key can be current.
    """

    version: Mapped[int] = mapped_column(default=1)
    is_current: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # What produced this version: "initial" run, a "followup" answer, or a manual "rerun".
    created_by: Mapped[str] = mapped_column(String(16), default="initial")
