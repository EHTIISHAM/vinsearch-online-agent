"""Block 1: get the cards (brand, VIN, parts).

The cards come from a test file (examples/sample_cases.txt) or from Asana (asana.py);
both return the same Card objects, so the lookup does not care where they came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class Part:
    name: str                          # Spanish text as written on the card
    expected_code: str | None = None   # only known in test data


@dataclass
class Card:
    case_id: int
    heading: str      # section heading in the test file, e.g. "SUZUKI replace for FORD"
    vehicle: str      # text before the VIN, e.g. "nissan kicks 2020"
    vin: str
    notes: str        # extra hints such as "local market", "Brasil"
    parts: list[Part] = field(default_factory=list)
    source_id: str = ""   # where the card came from (the Asana task id); empty for the TXT
    title: str = ""       # the Asana task name, e.g. "Varios q3 1234ABC"
    url: str = ""         # link to the Asana task


class CardSource(Protocol):
    def get_cards(self) -> list[Card]: ...


def normalize_code(code: str) -> str:
    """Catalogs show codes with spaces, dashes or dots; the shop writes them without."""
    return re.sub(r"[\s\-.]", "", code).upper()


_HEADING_RE = re.compile(r"^(\d+)\.\s+(.+)$")
_EXAMPLE_RE = re.compile(r"^ejem\w*\s*\d*\.?$", re.IGNORECASE)
_SEPARATOR_RE = re.compile(r"^[-_=*~\s]{3,}$")  # "---" between cards, not a part
_CODE_RE = re.compile(r"^c[oó]digo\s*:?\s*(.+)$", re.IGNORECASE)
_TOKEN_RE = re.compile(r"\b[A-Za-z0-9]{16,17}\b")
_PARENS_RE = re.compile(r"\(([^)]*)\)")


def _find_vin(line: str) -> re.Match | None:
    """A VIN-like token: 16-17 letters/digits with both letters and digits.

    16 is accepted on purpose so a mistyped VIN is still read (and then flagged).
    """
    for m in _TOKEN_RE.finditer(line):
        token = m.group(0)
        if any(c.isdigit() for c in token) and any(c.isalpha() for c in token):
            return m
    return None


def _is_colour_suffix(token: str) -> bool:
    """A VW/Audi colour or finish suffix written after a space: "4U8", "9B9", "01C", "GRU"."""
    return (len(token) == 3 and token.isalnum()
            and (any(c.isdigit() for c in token) or token.upper() == "GRU"))


def _first_code_token(text: str) -> str | None:
    """The code after "codigo": skip leading words without digits ("codigo tapa 195135633T").

    A colour suffix after a space belongs to the code ("codigo 0U1365005 4U8" -> "0U13650054U8").
    """
    tokens = text.split()
    for i, token in enumerate(tokens):
        if any(c.isdigit() for c in token):
            if i + 1 < len(tokens) and _is_colour_suffix(tokens[i + 1]):
                return token + tokens[i + 1]
            return token
    return None


def parse_test_cases(text: str) -> list[Card]:
    cards: list[Card] = []
    heading = ""
    heading_notes = ""
    current: Card | None = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            cards.append(current)
            current = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line or _EXAMPLE_RE.match(line) or _SEPARATOR_RE.match(line):
            continue

        # The code line first: some part codes look like VINs (N1WB17K824HB7JNV).
        code_match = _CODE_RE.match(line)
        if code_match:
            if current is not None and current.parts:
                code = _first_code_token(code_match.group(1))
                if code:
                    current.parts[-1].expected_code = normalize_code(code)
            continue

        vin_match = _find_vin(line)
        heading_match = _HEADING_RE.match(line)
        if heading_match and not vin_match:
            flush()
            heading_text = heading_match.group(2).strip()
            heading_notes = "; ".join(_PARENS_RE.findall(heading_text))
            heading = _PARENS_RE.sub("", heading_text).strip()
            continue

        if vin_match:
            flush()
            vehicle = line[: vin_match.start()].strip()
            trailing = line[vin_match.end():].strip()
            notes = [n for n in (heading_notes, "; ".join(_PARENS_RE.findall(trailing)) or trailing) if n]
            current = Card(
                case_id=len(cards) + 1,
                heading=heading,
                vehicle=vehicle,
                vin=vin_match.group(0).upper(),
                notes="; ".join(notes),
            )
            continue

        if current is not None:
            current.parts.append(Part(name=line))

    flush()
    return cards


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="cp1252")


class TxtCardSource:
    """Reads cards from the test-case text file."""

    def __init__(self, path: Path):
        self.path = path

    def get_cards(self) -> list[Card]:
        return parse_test_cases(_read_text(self.path))
