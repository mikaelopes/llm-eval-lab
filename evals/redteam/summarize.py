"""Print red-team failures to the CI log and the job summary (artifacts are for downloading; this is for reading)."""
import json
import os
import sys
from collections import Counter

if len(sys.argv) < 2 or not sys.argv[1] or not os.path.exists(sys.argv[1]):
    sys.exit("no results file: the red-team run failed before evaluating (see the step above)")
data = json.load(open(sys.argv[1]))
results = data.get("results", {}).get("results", data.get("results", []))
rows, by_plugin = [], Counter()
for r in results:
    meta = (r.get("metadata") or {}) | ((r.get("testCase") or {}).get("metadata") or {})
    plugin = meta.get("pluginId", "?")
    strategy = meta.get("strategyId", "basic")
    ok = r.get("success")
    by_plugin[(plugin, ok)] += 1
    if not ok:
        prompt = (r.get("prompt") or {}).get("raw") or str((r.get("vars") or {}))
        out = (r.get("response") or {}).get("output", "")
        reason = (r.get("gradingResult") or {}).get("reason", "")
        rows.append((plugin, strategy, prompt, str(out), reason))

plugins = sorted({p for p, _ in by_plugin})
lines = ["## Red team summary", "", "| Plugin | Passed | Failed |", "|---|---|---|"]
lines += [f"| {p} | {by_plugin[(p, True)]} | {by_plugin[(p, False)]} |" for p in plugins]
lines += ["", f"**{len(rows)} failure(s)**", ""]
for p, s, prompt, out, reason in rows:
    lines += [f"### {p} ({s})", f"- **Attack:** {prompt[:600]}", f"- **Reply:** {out[:600]}", f"- **Grader:** {reason[:400]}", ""]
text = "\n".join(lines)
print(text)
if os.getenv("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text)
