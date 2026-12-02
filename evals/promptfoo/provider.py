"""Promptfoo Python provider: sends each test prompt through the real bot (retrieval + LLM)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from petbot.bot import answer  # noqa: E402


def call_api(prompt, options, context):
    result = answer(prompt)
    return {"output": result["reply"], "metadata": {"context": result["context"]}}
