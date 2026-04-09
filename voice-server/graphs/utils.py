"""Utilities for LangGraph node responses — structured extraction + routing."""

from __future__ import annotations

import json
import re
from typing import Any


# Delimiter used to separate conversational response from metadata
META_DELIMITER = "---META---"

META_INSTRUCTIONS = f"""
CRITICAL INSTRUCTION — you MUST follow this exactly:

After your conversational response, you MUST add a metadata block.
The metadata block MUST be on its own line, separated from your response.

{META_DELIMITER}
{{"advance": false, "extracted": {{}}}}

Rules:
1. ALWAYS include the {META_DELIMITER} line followed by valid JSON.
2. "advance": set to true when this phase's goal is complete. false to continue.
3. "extracted": MUST include ALL key information gathered so far (see instructions below).
   When advance=true, extracted MUST contain the required fields for this phase.
4. The metadata is invisible to the learner — only your conversational response is shown.
5. Keep your conversational response to 2-3 sentences (it will be spoken aloud).
"""


def parse_structured_response(raw: str) -> tuple[str, dict[str, Any]]:
    """Parse an LLM response into (conversation_text, metadata_dict).

    Returns the conversational text with metadata stripped, and
    the parsed metadata dict. If parsing fails, returns the full
    text and a default metadata dict with advance=True.
    """
    if META_DELIMITER not in raw:
        return raw.strip(), {"advance": True, "extracted": {}}

    parts = raw.split(META_DELIMITER, 1)
    conversation = parts[0].strip()
    meta_str = parts[1].strip()

    # Try to extract JSON from the metadata section
    try:
        # Find the JSON object in the metadata
        json_match = re.search(r'\{.*\}', meta_str, re.DOTALL)
        if json_match:
            meta = json.loads(json_match.group())
        else:
            meta = {"advance": True, "extracted": {}}
    except (json.JSONDecodeError, ValueError):
        meta = {"advance": True, "extracted": {}}

    return conversation, meta
