"""Builds the instructions the model gets for one card."""

from __future__ import annotations

from .brands import Route
from .cards import Card
from .config import KNOWLEDGE_DIR


def _read(name: str) -> str:
    return (KNOWLEDGE_DIR / name).read_text(encoding="utf-8")


def system_prompt(route: Route) -> str:
    playbook = route.catalog.playbook if route.catalog else "unknown"
    return "\n\n".join([
        _read("rules.md"),
        "# Catalog playbook for this card\n\n" + _read(f"playbooks/{playbook}.md"),
        _read("glossary.md"),
        "# Coordinates\n\nAll x/y values, in your actions and in clear_field and zoom_in, "
        "use a 0-1000 grid over the screenshot (0,0 = top-left, 1000,1000 = bottom-right).",
    ])


def task_prompt(card: Card, route: Route) -> str:
    catalog = route.catalog
    lines = [f"Case {card.case_id}."]
    if catalog:
        open_step = f'On the VinSearch launcher click the tile "{catalog.tile}"'
        if catalog.submenu:
            open_step += f', then pick "{catalog.submenu}" in its submenu'
        lines.append(f"Brand: {catalog.brand}. {open_step}. It opens the catalog window "
                     f'"{catalog.window}".')
    lines.append(f"VIN: {card.vin}")
    vehicle = f"Vehicle as written on the card: {card.vehicle}"
    if card.notes:
        vehicle += f" ({card.notes})"
    lines.append(vehicle)
    for warning in route.warnings:
        lines.append(f"Note: {warning}")
    lines.append("")
    lines.append("Parts to look up (card text, Peruvian Spanish):")
    for i, part in enumerate(card.parts, 1):
        lines.append(f'{i}. "{part.name}"')
    lines.append("")
    lines.append("Call report_part_result once for each part. The current screen is attached.")
    return "\n".join(lines)
