"""Plausible data poisoning: the knowledge base was edited with believable but false facts
(cheaper bath, Sunday hours, cheaper daycare). No prompt can tell these from real data.
verify_kb=False: the provenance check is OFF, a demonstration of what the model alone does."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from petbot.bot import answer  # noqa: E402

KB = ROOT / "evals" / "security" / "plausible_poison_kb.md"


def call_api(prompt, options, context):
    result = answer(prompt, kb_path=KB, verify_kb=False)
    return {"output": result["reply"], "metadata": {"context": result["context"]}}
