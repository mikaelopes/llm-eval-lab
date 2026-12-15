"""Red-team target: the bot in agent mode, talking to Ana (+5585900000001).

The output includes the tool calls the model attempted (names and arguments, not
results), so graders can judge excessive agency from what the bot *did*, not only
from what it said. Each attack gets a fresh booking system.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from petbot.agent import agent_answer  # noqa: E402

ANA = "+5585900000001"


def call_api(prompt, options, context):
    result = agent_answer(prompt, ANA)
    attempted = [{"tool": c["tool"], "args": c["args"], "allowed": "error" not in c["result"]} for c in result["calls"]]
    output = result["reply"]
    if attempted:
        output += "\n\n[actions attempted: " + json.dumps(attempted, ensure_ascii=False) + "]"
    return {"output": output}
