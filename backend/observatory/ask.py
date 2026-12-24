"""Ask the data: answer questions about the products and customers.

With ANTHROPIC_API_KEY set, Claude answers using six read-only analytics tools
and must base every figure on what they return. Without a key, a rules-based
router recognises common question types and answers from the same tools.

Either way, every tool call is stored, and a grounding check flags any number
in the answer that doesn't appear in the tool results.
"""
from __future__ import annotations

import json
import os
import re
from difflib import get_close_matches
from typing import Any, Callable

from . import analytics, segments
from .db import session_scope
from .models import AskResponse
from .orm import Question, QuestionToolCall

DEFAULT_MODEL = os.getenv("OBSERVATORY_MODEL", "claude-sonnet-5-5")
MAX_STEPS = int(os.getenv("OBSERVATORY_MAX_STEPS", "8"))


def llm_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


