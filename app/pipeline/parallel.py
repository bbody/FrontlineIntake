import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.core.config import settings
from app.pipeline import artifacts

logger = logging.getLogger(__name__)


def run_per_diagnosis(
    pending: list[str],
    existing: dict | None,
    work: Callable[[str], dict],
    on_done: Callable[[dict], None] | None,
    label: str,
) -> dict:
    """Run `work(diagnosis)` for each pending diagnosis, one thread per diagnosis.

    Results are merged into a copy of `existing`. After each diagnosis finishes,
    `on_done` receives the results so far (called on the calling thread) so progress
    survives a failure in another diagnosis. The first error is raised once every
    thread has finished.
    """
    results = dict(existing or {})

    logger.info("%s: %d already done, %d to run", label, len(results), len(pending))
    if not pending:
        return results

    errors: list[BaseException] = []

    with ThreadPoolExecutor(max_workers=settings.llm_max_workers) as executor:
        futures = {artifacts.submit(executor, work, diagnosis): diagnosis for diagnosis in pending}
        for future in as_completed(futures):
            diagnosis = futures[future]
            try:
                results[diagnosis] = future.result()
            except Exception as error:
                logger.error("%s failed for one diagnosis: %s", label, error)
                errors.append(error)
                continue
            if on_done is not None:
                on_done(dict(results))

    if errors:
        raise errors[0]

    return results
