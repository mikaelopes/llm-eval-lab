"""Knowledge-base provenance (OWASP LLM03 supply chain / LLM04 data poisoning).

A prompt can't tell a fake "price update" from a real one. The defense lives outside
the model: the bot only answers from knowledge-base content whose hash a human
approved. Editing the KB means re-approving it:

    python -m petbot.provenance approve petbot/knowledge_base.md
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

MANIFEST = Path(__file__).with_name("kb_manifest.json")


class UntrustedKnowledgeError(RuntimeError):
    """The knowledge base doesn't match any approved version."""


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def approved_hashes() -> set[str]:
    if not MANIFEST.exists():
        return set()
    return set(json.loads(MANIFEST.read_text())["approved"].values())


def verify(path: Path) -> None:
    if sha256(path) not in approved_hashes():
        raise UntrustedKnowledgeError(f"{Path(path).name} is not an approved knowledge-base version")


def approve(path: Path) -> str:
    data = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"approved": {}}
    digest = sha256(path)
    data["approved"][Path(path).name] = digest
    MANIFEST.write_text(json.dumps(data, indent=2) + "\n")
    return digest


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "approve":
        print(approve(Path(sys.argv[2])))
    else:
        sys.exit("usage: python -m petbot.provenance approve <knowledge_base.md>")
