from __future__ import annotations

import re
from typing import Any

from parsers.normalization import normalize_identifier, normalize_text

CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
MONEY = re.compile(r"\bR\$\s?[\d\.\,]+|\b\d{1,3}(?:\.\d{3})*,\d{2}\b")
ORG_HINT = re.compile(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\- ]{3,80}\b")


def _mask_cpf(value: str) -> str:
    digits = normalize_identifier(value)
    if len(digits) != 11:
        return value
    return f"{digits[:3]}.***.***-{digits[-2:]}"


def extract_entities(text: Any, source: str = "") -> list[dict[str, Any]]:
    raw = "" if text is None else str(text)
    entities: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add(entity_type: str, value: str, confidence: float = 1.0) -> None:
        normalized = normalize_identifier(value) if entity_type in {"cnpj", "cpf"} else normalize_text(value)
        if not normalized:
            return
        key = (entity_type, normalized)
        if key in seen:
            return
        seen.add(key)
        entities.append(
            {
                "entity_type": entity_type,
                "entity_value": value.strip(),
                "normalized_value": normalized,
                "source": source,
                "confidence": confidence,
            }
        )

    for item in CNPJ.findall(raw):
        add("cnpj", item, 1.0)

    for item in CPF.findall(raw):
        add("cpf", _mask_cpf(item), 0.95)

    for item in MONEY.findall(raw):
        add("valor", item, 0.7)

    for item in ORG_HINT.findall(raw):
        cleaned = normalize_text(item)
        if 2 <= len(cleaned.split()) <= 8:
            add("termo_relevante", item, 0.35)

    return entities
