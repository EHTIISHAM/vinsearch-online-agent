"""Block 3: put the results back.

For the demo the results go to files in output/<run>/:
  cards.txt      the cards as they came in, with the code under each part
                 (the text that will go back on the Asana card)
  results.txt    readable, one block per card, with path, reason and proof
  results.jsonl  one JSON line per card, for tools
  summary.txt    the score against the expected codes in the test file
  screenshots/   the screen at the moment each code was reported (proof)
With Asana, asana.AsanaResultSink also writes these files, then puts the codes on the card.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

from .cards import Card, normalize_code

STATUSES = ("FOUND", "DOUBT", "NOT_FOUND", "VIN_INVALID", "CATALOG_UNAVAILABLE", "ERROR")


@dataclass
class PartResult:
    part_name: str
    status: str
    code: str | None = None
    alternatives: list[str] = field(default_factory=list)
    reason: str = ""
    catalog_path: str = ""
    screenshot: str | None = None      # path relative to the run folder
    expected_code: str | None = None

    @property
    def match(self) -> str | None:
        """How the result compares with the expected code (test data only)."""
        if not self.expected_code:
            return None
        expected = normalize_code(self.expected_code)
        if self.code and normalize_code(self.code) == expected:
            return "MATCH"
        if any(normalize_code(a) == expected for a in self.alternatives):
            return "IN ALTERNATIVES"
        return "MISS"


@dataclass
class CardResult:
    card: Card
    catalog: str
    parts: list[PartResult]
    warnings: list[str] = field(default_factory=list)
    steps: int = 0
    seconds: float = 0.0


class ResultSink(Protocol):
    def write(self, result: CardResult) -> None: ...
    def close(self) -> str: ...


def _format_card(result: CardResult) -> str:
    card = result.card
    lines = [
        f"=== Case {card.case_id} · {card.vehicle} · VIN {card.vin} ===",
        f"Catalog:  {result.catalog}",
    ]
    if card.notes:
        lines.append(f"Notes:    {card.notes}")
    for warning in result.warnings:
        lines.append(f"Warning:  {warning}")
    for part in result.parts:
        code = f" {part.code}" if part.code else ""
        lines.append(f"- {part.part_name}")
        lines.append(f"    Result:       {part.status}{code}")
        if part.alternatives:
            lines.append(f"    Alternatives: {', '.join(part.alternatives)}")
        if part.expected_code:
            lines.append(f"    Expected:     {part.expected_code} -> {part.match}")
        if part.catalog_path:
            lines.append(f"    Path:         {part.catalog_path}")
        if part.reason:
            lines.append(f"    Why:          {part.reason}")
        if part.screenshot:
            lines.append(f"    Proof:        {part.screenshot}")
    lines.append(f"    ({result.steps} agent steps, {result.seconds:.0f} s)")
    return "\n".join(lines) + "\n\n"


# What goes under each part on the card, in the shop's own words (Spanish).
_CARD_STATUS_TEXT = {
    "NOT_FOUND": "NO ENCONTRADO en el catalogo",
    "VIN_INVALID": "VIN INVALIDO, revisar el VIN",
    "CATALOG_UNAVAILABLE": "CATALOGO NO DISPONIBLE, buscar a mano",
    "ERROR": "SIN RESULTADO, buscar a mano",
}


def part_code_line(part: PartResult) -> str:
    """The line that goes under a part on the card, e.g. "codigo 0U1365005 (DUDA, otras opciones: ...)"."""
    if part.status == "DOUBT" and part.code:
        others = ", ".join(part.alternatives)
        return f"codigo {part.code} (DUDA" + (f", otras opciones: {others})" if others else ")")
    if part.code and part.status == "FOUND":
        return f"codigo {part.code}"
    if part.status == "ERROR" and part.reason.startswith("Unknown brand"):
        return "codigo: MARCA NO RECONOCIDA, buscar a mano"
    return f"codigo: {_CARD_STATUS_TEXT.get(part.status, part.status)}"


def format_card_text(result: CardResult) -> str:
    """The card as it came in, with a 'codigo' line under each part: what goes back on the card."""
    card = result.card
    lines = [f"{card.vehicle} {card.vin}".strip()]
    for part in result.parts:
        lines.append(part.part_name)
        lines.append(part_code_line(part))
    return "\n".join(lines) + "\n\n"


class TxtResultSink:
    """Writes results to the run folder as each card finishes."""

    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._results: list[CardResult] = []

    def write(self, result: CardResult) -> None:
        self._results.append(result)
        with open(self.run_dir / "cards.txt", "a", encoding="utf-8") as f:
            f.write(format_card_text(result))
        with open(self.run_dir / "results.txt", "a", encoding="utf-8") as f:
            f.write(_format_card(result))
        record = {
            "case_id": result.card.case_id,
            "vehicle": result.card.vehicle,
            "vin": result.card.vin,
            "catalog": result.catalog,
            "warnings": result.warnings,
            "steps": result.steps,
            "seconds": round(result.seconds, 1),
            "parts": [asdict(p) | {"match": p.match} for p in result.parts],
        }
        with open(self.run_dir / "results.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def close(self) -> str:
        summary = summarize(self._results)
        (self.run_dir / "summary.txt").write_text(summary, encoding="utf-8")
        return summary


def summarize(results: list[CardResult]) -> str:
    parts = [p for r in results for p in r.parts]
    statuses = Counter(p.status for p in parts)
    with_expected = [p for p in parts if p.expected_code]
    matches = Counter(p.match for p in with_expected)

    lines = [f"Cards: {len(results)}   Parts: {len(parts)}", ""]
    lines.append("Results by status:")
    for status in STATUSES:
        if statuses[status]:
            lines.append(f"  {status:<20} {statuses[status]}")
    if with_expected:
        lines += [
            "",
            f"Against the expected codes ({len(with_expected)} parts):",
            f"  Best code = expected      {matches['MATCH']}",
            f"  Expected in alternatives  {matches['IN ALTERNATIVES']}",
            f"  Missed                    {matches['MISS']}",
        ]
        misses = [(r.card.case_id, p) for r in results for p in r.parts if p.match == "MISS"]
        for case_id, p in misses:
            lines.append(f"    case {case_id}: {p.part_name}: got {p.status} {p.code or ''}, expected {p.expected_code}")
    total_seconds = sum(r.seconds for r in results)
    lines += ["", f"Total time: {total_seconds / 60:.1f} min"]
    return "\n".join(lines) + "\n"
