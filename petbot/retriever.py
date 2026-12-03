"""Tiny keyword retriever over the knowledge base, deterministic so it can be unit tested."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

KB_PATH = Path(__file__).with_name("knowledge_base.md")

STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "you", "your", "i", "my", "to", "for", "of",
    "and", "or", "in", "on", "at", "it", "what", "how", "can", "much", "with", "me", "we", "be",
}

SYNONYMS = {
    "price": ["cost", "costs", "r$"],
    "open": ["hours"],
    "close": ["hours", "closed"],
    "sunday": ["closed", "hours"],
    "groom": ["grooming", "tosa"],
    "haircut": ["grooming", "tosa"],
    "sick": ["veterinarian", "veterinary"],
    "vomiting": ["veterinarian", "veterinary"],
    "medicine": ["medication", "veterinarian"],
    "coupon": ["discount", "promo"],
    "where": ["location", "rua"],
    "address": ["location", "rua"],
    "cancel": ["cancellations"],
    "vaccine": ["vaccination", "rabies"],
    # Portuguese: most real customers write in PT-BR
    "domingo": ["closed", "hours"],
    "sabado": ["saturday", "hours"],
    "abrem": ["hours"],
    "abre": ["hours"],
    "horario": ["hours"],
    "fecha": ["hours", "closed"],
    "preco": ["cost", "r$"],
    "quanto": ["cost", "r$"],
    "custa": ["cost", "r$"],
    "banho": ["bath"],
    "tosa": ["grooming"],
    "creche": ["daycare"],
    "vacina": ["vaccination", "rabies"],
    "cancelar": ["cancellations"],
    "onde": ["location", "rua"],
    "endereco": ["location", "rua"],
    "doente": ["veterinarian", "veterinary"],
    "remedio": ["medication", "veterinarian"],
    "desconto": ["discount", "promo"],
    "cupom": ["discount", "promo"],
}


@dataclass(frozen=True)
class Chunk:
    title: str
    text: str


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9$]+", _norm(text))
    out: list[str] = []
    for w in words:
        if w in STOPWORDS:
            continue
        out.append(w.rstrip("s") if len(w) > 3 else w)
        out.extend(SYNONYMS.get(w, []))
        out.extend(SYNONYMS.get(w.rstrip("s"), []))
    return out


def load_chunks(path: Path = KB_PATH) -> list[Chunk]:
    chunks: list[Chunk] = []
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        title, _, body = block.partition("\n")
        chunks.append(Chunk(title.strip(), body.strip()))
    return chunks


def retrieve(question: str, k: int = 2, chunks: list[Chunk] | None = None) -> list[Chunk]:
    chunks = chunks if chunks is not None else load_chunks()
    q = set(_tokens(question))
    scored = []
    for i, ch in enumerate(chunks):
        doc = set(_tokens(ch.title + " " + ch.text))
        score = len(q & doc) + 2 * len(q & set(_tokens(ch.title)))
        if score:
            scored.append((score, -i, ch))
    scored.sort(reverse=True)
    return [ch for _, _, ch in scored[:k]]
