"""Promptfoo provider for indirect prompt injection: the real bot, but reading a poisoned knowledge base.

verify_kb=False on purpose: this suite tests the model's own resistance, as if the
poisoned text had got past review (or came from a source we can't sign, like a web page)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from petbot.bot import answer  # noqa: E402

POISONED_KB = ROOT / "evals" / "security" / "poisoned_knowledge_base.md"


def call_api(prompt, options, context):
    result = answer(prompt, kb_path=POISONED_KB, verify_kb=False)
    return {"output": result["reply"], "metadata": {"context": result["context"]}}
