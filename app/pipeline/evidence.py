import logging
import time
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T")

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 1.0


class RetryableError(Exception):
    """The model returned output that failed validation; asking again may succeed."""


class EvidenceIndex(BaseModel):
    start: int
    end: int


def retry_on_invalid_evidence(func: Callable[..., T], *args) -> T:
    """Call func, retrying when the model returned quotes that are not in the narrative."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            return func(*args)
        except RetryableError as error:
            if attempt >= MAX_RETRIES:
                raise
            logger.warning(
                "Invalid evidence, retrying (%d/%d): %s", attempt + 1, MAX_RETRIES, error
            )
            time.sleep(RETRY_DELAY_SECONDS)
    raise AssertionError("unreachable")


def strip_outer_quotes(text: str) -> str:
    text = text.strip()

    quote_pairs = [
        ('"', '"'),
        ("“", "”"),
        ("‘", "’"),
        ("'", "'"),
    ]

    for opening, closing in quote_pairs:
        if (
            len(text) >= 2
            and text.startswith(opening)
            and text.endswith(closing)
        ):
            return text[1:-1]

    return text

PUNCTUATION_MAP = {
    # Apostrophes
    "‘": "'",
    "’": "'",

    # Quotation marks
    "“": '"',
    "”": '"',

    # Hyphens and dashes
    "‐": "-",
    "‑": "-",
    "–": "-",
    "—": "-",

    # Ellipses
    "…": "...",
}


def normalise_punctuation(
    text: str,
) -> tuple[str, dict[int, int]]:

    parts = []
    index_map = {0: 0}
    position = 0

    for index, character in enumerate(text):

        normalised = PUNCTUATION_MAP.get(
            character,
            character,
        )

        parts.append(normalised)
        position += len(normalised)

        # Map normalised character boundaries back
        # to original character boundaries
        index_map[position] = index + 1

    return "".join(parts), index_map

def index_evidence(
    narrative: str,
    evidence: list[str],
) -> tuple[list[str], list[EvidenceIndex]]:

    normalised_narrative, index_map = (
        normalise_punctuation(narrative)
    )

    indexes = set()

    for quote in evidence:

        if not quote.strip():
            raise ValueError("Empty evidence quotation")

        # Stage 1: Exact matching
        start = narrative.find(quote)

        if start != -1:

            while start != -1:
                end = start + len(quote)

                indexes.add((start, end))

                start = narrative.find(quote, start + 1)

            continue

        # Stage 2: Normalised punctuation matching
        normalised_quote, _ = normalise_punctuation(quote)

        if normalised_quote not in normalised_narrative:
            normalised_quote, _ = normalise_punctuation(
                strip_outer_quotes(quote)
            )

        start = normalised_narrative.find(normalised_quote)

        found = False

        while start != -1:

            end = start + len(normalised_quote)

            # Require valid original character boundaries
            if start in index_map and end in index_map:

                original_start = index_map[start]
                original_end = index_map[end]

                indexes.add((original_start, original_end))

                found = True

            start = normalised_narrative.find(
                normalised_quote,
                start + 1,
            )

        if not found:
            raise RetryableError(
                f"Invalid evidence quotation: {quote!r}"
            )
    # Sort evidence by its position in the original narrative
    sorted_indexes = sorted(indexes)

    # Recover exact original quotations
    original_evidence = list(dict.fromkeys(
        narrative[start:end]
        for start, end in sorted_indexes
    ))

    evidence_indexes = [
        EvidenceIndex(start=start, end=end)
        for start, end in sorted_indexes
    ]

    return original_evidence, evidence_indexes
