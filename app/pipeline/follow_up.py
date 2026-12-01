"""Doctor's notes: answers the doctor recorded after asking the patient a follow-up question.

When a diagnosis is re-evaluated, the relevant answers are sent along with the original
narrative, in an optional "doctors_notes" field, so the model can take them into account.
"""

# Name of the optional field in the model input.
DOCTORS_NOTES_FIELD = "doctors_notes"

FOLLOW_UP_NOTE = """

Doctor's notes:

- The input may include "doctors_notes": answers that a doctor recorded after asking the patient
  follow-up questions about the narrative. Each has the question that was asked and the answer.
- Treat these as additional information reported by the patient. Use them together with the
  original narrative, and state in your assessment when a conclusion relies on them.
- The doctor's notes are not part of the original narrative. Never use them as an evidence
  quotation: evidence must still be exact substrings of the original narrative.
- Do not treat a missing note as evidence for or against anything.
"""


def instructions_with_follow_ups(instructions: str, follow_ups: list[dict] | None) -> str:
    """The instructions, with the note about doctor's notes added only when there are some."""
    return instructions + FOLLOW_UP_NOTE if follow_ups else instructions
