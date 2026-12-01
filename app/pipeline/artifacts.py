"""Save what is sent to and returned from OpenAI, so it can be inspected afterwards.

Every model call is written as a JSON file under `<artifacts dir>/<patient id>/`:

    01_symptoms.json
    02_symptom_details/<symptom>.json              one file per symptom
    03_preliminary_diagnosis.json
    04_criteria/<diagnosis>/<criterion>.json       one folder per diagnosis, one file per criterion
    05_synthesis/<diagnosis>.json                  one file per diagnosis

A file holds the full `request` (model, instructions, input, output schema) and the full raw
`response` from OpenAI. If the call failed, it holds the `request` and the `error`. A file is
never overwritten: calling the same step again (a retry, or a re-evaluation after a follow-up
answer) writes `<name>.v2.json`, `<name>.v3.json`, and so on.

The patient is taken from a context variable set by the Celery task, so the pipeline functions do
not need to know about it. Writing artifacts never stops the pipeline: failures are only logged.
"""

import contextvars
import json
import logging
import re
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Executor, Future
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

_patient_id: contextvars.ContextVar[int | None] = contextvars.ContextVar("artifact_patient_id", default=None)


def root() -> Path | None:
    """Where artifacts are written, or None if they are turned off (ARTIFACTS_DIR set empty)."""
    return Path(settings.artifacts_dir) if settings.artifacts_dir else None


@contextmanager
def for_patient(patient_id: int) -> Iterator[None]:
    """Everything recorded inside this block is saved under the patient's folder."""
    token = _patient_id.set(patient_id)
    try:
        yield
    finally:
        _patient_id.reset(token)


def submit(executor: Executor, function: Callable[..., T], *args: Any) -> Future[T]:
    """`executor.submit`, but the worker thread keeps the current patient (threads do not inherit it)."""
    return executor.submit(contextvars.copy_context().run, function, *args)


def _safe(part: str) -> str:
    """A name that is safe to use as a file or folder name (no slashes, no '..')."""
    cleaned = re.sub(r"[^a-z0-9_-]+", "_", part.lower()).strip("_")
    return cleaned[:80] or "unnamed"


def to_jsonable(value: Any) -> Any:
    """Turn a request or response (including OpenAI SDK objects) into plain JSON data."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, type) and issubclass(value, BaseModel):
        return {"name": value.__name__, "json_schema": value.model_json_schema()}
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [to_jsonable(item) for item in value]
    if hasattr(value, "model_dump"):
        try:
            return value.model_dump(mode="json")
        except Exception:  # noqa: BLE001 - fall through to a plain description
            pass
    if hasattr(value, "__dict__"):
        return {key: to_jsonable(item) for key, item in vars(value).items() if not key.startswith("_")}
    return repr(value)


def _unused_path(path: Path) -> Path:
    if not path.exists():
        return path
    version = 2
    while True:
        candidate = path.with_name(f"{path.stem}.v{version}{path.suffix}")
        if not candidate.exists():
            return candidate
        version += 1


def _write(parts: list[str], data: dict) -> None:
    patient_id = _patient_id.get()
    base = root()
    if patient_id is None or base is None:
        return
    try:
        *folders, name = [_safe(part) for part in parts]
        directory = base / str(patient_id) / Path(*folders) if folders else base / str(patient_id)
        directory.mkdir(parents=True, exist_ok=True)
        path = _unused_path(directory / f"{name}.json")
        text = json.dumps(data, indent=2, ensure_ascii=False, default=repr)
        path.write_text(text, encoding="utf-8")
        logger.debug("Saved artifact %s", path)
    except Exception:  # noqa: BLE001 - never let this break the pipeline
        logger.warning("Could not save artifact %s", "/".join(parts), exc_info=True)


class Call:
    """Set `response` to what the model returned."""

    response: Any = None


@contextmanager
def record_call(parts: list[str], request: dict) -> Iterator[Call]:
    """Record one model call. Wrap only the API call itself, so the response is saved before
    anything validates it.

        request = {"model": ..., "instructions": ..., "input": ...}
        with artifacts.record_call(["01_symptoms"], request) as call:
            call.response = client.responses.parse(**request)
    """
    call = Call()
    started = time.monotonic()
    try:
        yield call
    except BaseException as error:
        _write(
            parts,
            {
                "saved_at": datetime.now(UTC).isoformat(),
                "request": to_jsonable(request),
                "error": f"{type(error).__name__}: {error}",
            },
        )
        raise
    _write(
        parts,
        {
            "saved_at": datetime.now(UTC).isoformat(),
            "seconds": round(time.monotonic() - started, 2),
            "request": to_jsonable(request),
            "response": to_jsonable(call.response),
        },
    )
