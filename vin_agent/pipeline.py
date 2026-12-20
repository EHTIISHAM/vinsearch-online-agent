"""Runs one card through the three blocks: card in → VinSearch lookup → result out."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from google import genai

from .agent import CaseAgent
from .brands import check_vin, route
from .browser import HorizonBrowser
from .cards import Card, normalize_code
from .config import Settings
from .prompts import system_prompt, task_prompt
from .results import CardResult, PartResult

log = logging.getLogger(__name__)


def _all_parts(card: Card, status: str, reason: str) -> list[PartResult]:
    return [PartResult(part_name=p.name, status=status, reason=reason,
                       expected_code=p.expected_code) for p in card.parts]


def process_card(card: Card, browser: HorizonBrowser, client: genai.Client,
                 settings: Settings, run_dir: Path) -> CardResult:
    started = time.monotonic()
    routed = route(card)
    catalog_name = routed.catalog.window if routed.catalog else "?"
    for warning in routed.warnings:
        log.warning("Case %d: %s", card.case_id, warning)

    if routed.catalog is None:
        return CardResult(card, catalog_name, _all_parts(card, "ERROR", "Unknown brand."),
                          routed.warnings, 0, time.monotonic() - started)

    vin_problems = check_vin(card.vin)
    if vin_problems:
        # A wrong VIN would give codes for the wrong car: stop here instead of guessing.
        reason = " ".join(vin_problems) + " Please check the VIN on the card."
        return CardResult(card, catalog_name, _all_parts(card, "VIN_INVALID", reason),
                          routed.warnings, 0, time.monotonic() - started)

    agent = CaseAgent(
        client=client,
        model=settings.model,
        browser=browser,
        system_prompt=system_prompt(routed),
        task_prompt=task_prompt(card, routed),
        parts=card.parts,
        evidence_dir=run_dir / "screenshots",
        case_id=card.case_id,
        max_steps=settings.max_steps_per_case,
        wrap_up_after=settings.wrap_up_after_steps,
        mark_etka_rows=routed.catalog.playbook == "etka",
        thinking_level=settings.thinking_level,
        answer_dialogs=settings.auto_language_ok,
        fix_keyboard=settings.auto_keyboard_en,
    )
    outcome = agent.run()
    log.info("Case %d finished: %s (%d steps, %d input (%d cached) / %d output tokens)", card.case_id,
             outcome.stop_reason, outcome.steps, outcome.input_tokens, outcome.cached_tokens,
             outcome.output_tokens)

    parts: list[PartResult] = []
    for index, part in enumerate(card.parts, 1):
        report = outcome.reports.get(index)
        if report is None:
            parts.append(PartResult(part_name=part.name, status="ERROR",
                                    reason=f"No result reported ({outcome.stop_reason}).",
                                    expected_code=part.expected_code))
            continue
        code = normalize_code(report.get("code") or "") or None
        alternatives = []
        for alt in report.get("alternatives") or []:
            alt = normalize_code(alt)
            if alt and alt != code and alt not in alternatives:
                alternatives.append(alt)
        screenshot = outcome.screenshots.get(index)
        parts.append(PartResult(
            part_name=part.name,
            status=report["status"],
            code=code,
            alternatives=alternatives,
            reason=report.get("reason", ""),
            catalog_path=report.get("catalog_path", ""),
            screenshot=f"screenshots/{screenshot}" if screenshot else None,
            expected_code=part.expected_code,
        ))

    warnings = list(routed.warnings)
    if outcome.stop_reason != "done":
        warnings.append(f"Agent stopped: {outcome.stop_reason}")
    return CardResult(card, catalog_name, parts, warnings, outcome.steps,
                      time.monotonic() - started)
