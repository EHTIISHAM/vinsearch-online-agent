"""Which VinSearch tile and playbook to use for a card, and basic VIN checks.

The brand is taken from the VIN's first characters (the manufacturer code)
when we know it, because card headings can be wrong (a Peugeot was filed under
Citroen in the test file). Otherwise the brand named on the card is used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .cards import Card


@dataclass(frozen=True)
class CatalogInfo:
    brand: str      # canonical brand name
    tile: str       # name on the VinSearch launcher tile
    window: str     # title of the catalog window it opens
    playbook: str   # file stem in knowledge/playbooks
    submenu: str | None = None  # entry to pick if the tile opens a submenu


CATALOGS: dict[str, CatalogInfo] = {c.brand: c for c in [
    CatalogInfo("NISSAN", "Nissan", "Nissan Dealer", "dealer"),
    CatalogInfo("TOYOTA", "Toyota", "Toyota Dealer", "dealer"),
    CatalogInfo("LEXUS", "Lexus", "Lexus Dealer", "dealer"),
    CatalogInfo("FORD", "Ford", "Ford Dealer", "dealer"),
    CatalogInfo("MAZDA", "Mazda", "Mazda Local", "dealer", submenu="All region, local"),
    CatalogInfo("KIA", "Kia", "KIA", "snapon"),
    CatalogInfo("HYUNDAI", "Hyundai", "Hyundai", "snapon"),
    CatalogInfo("PEUGEOT", "Peugeot", "Peugeot Dealer (Service Box)", "psa"),
    CatalogInfo("CITROEN", "Citroen", "Citroen Dealer (Service Box)", "psa"),
    CatalogInfo("RENAULT", "Renault", "Renault Dialogys", "renault"),
    CatalogInfo("MITSUBISHI", "Mitsubishi", "Mitsubishi Professional", "mitsubishi"),
    CatalogInfo("MERCEDES BENZ", "Mercedes", "Mercedes Dealer", "mercedes"),
    CatalogInfo("AUDI", "Audi", "ETKA Audi", "etka"),
    CatalogInfo("VOLKSWAGEN", "Volkswagen", "ETKA Volkswagen", "etka"),
    CatalogInfo("HONDA", "Honda", "Honda Dealer", "honda"),
    CatalogInfo("BMW", "BMW", "BMW Dealer EN", "bmw"),
    CatalogInfo("JEEP", "Jeep", "Jeep Dealer (EPER)", "eper", submenu="Dealer (EPER)"),
    CatalogInfo("LAND ROVER", "Land Rover", "LandRover Jaguar Dealer", "jlr"),
    CatalogInfo("CHEVROLET", "Chevrolet", "GMIO", "gmio"),
    CatalogInfo("SUZUKI", "Suzuki", "(not mapped yet)", "unknown"),
]}

# Words on the card → canonical brand. Includes the test file's spellings.
BRAND_ALIASES: dict[str, str] = {
    "nissan": "NISSAN", "toyota": "TOYOTA", "lexus": "LEXUS", "ford": "FORD",
    "mazda": "MAZDA", "kia": "KIA", "hyundai": "HYUNDAI", "peugeot": "PEUGEOT",
    "citroen": "CITROEN", "citroën": "CITROEN", "renault": "RENAULT",
    "mitsubishi": "MITSUBISHI", "mercedes": "MERCEDES BENZ",
    "mercedes benz": "MERCEDES BENZ", "mercedes-benz": "MERCEDES BENZ",
    "audi": "AUDI", "volkswagen": "VOLKSWAGEN", "vw": "VOLKSWAGEN",
    "honda": "HONDA", "bmw": "BMW", "jeep": "JEEP", "land rover": "LAND ROVER",
    "landrover": "LAND ROVER", "chevrolet": "CHEVROLET", "chervolet": "CHEVROLET",
    "suzuki": "SUZUKI",
}

# Manufacturer codes (start of the VIN) → brand. Longest match wins,
# so "JTJ" (Lexus) beats "JT" (Toyota) and "JMY" (Mitsubishi) beats "JM" (Mazda).
WMI_BRANDS: dict[str, str] = {
    "3N1": "NISSAN", "3N6": "NISSAN", "3N8": "NISSAN", "JN": "NISSAN",
    "8AJ": "TOYOTA", "JT": "TOYOTA", "MR0": "TOYOTA",
    "JTJ": "LEXUS", "JTH": "LEXUS",
    "6FP": "FORD", "MNB": "FORD", "8AF": "FORD", "9BF": "FORD", "1FA": "FORD", "1FT": "FORD",
    "JM": "MAZDA",
    "KNA": "KIA", "KND": "KIA", "LJD": "KIA",
    "KMH": "HYUNDAI", "KM8": "HYUNDAI", "MAL": "HYUNDAI",
    "VF3": "PEUGEOT", "936": "PEUGEOT", "8AD": "PEUGEOT",
    "VF7": "CITROEN", "935": "CITROEN", "8BC": "CITROEN",
    "VF1": "RENAULT", "93Y": "RENAULT", "8A1": "RENAULT", "9FB": "RENAULT",
    "JMY": "MITSUBISHI", "JMB": "MITSUBISHI", "JA3": "MITSUBISHI", "JA4": "MITSUBISHI",
    "WDB": "MERCEDES BENZ", "WDC": "MERCEDES BENZ", "WDD": "MERCEDES BENZ",
    "W1K": "MERCEDES BENZ", "W1N": "MERCEDES BENZ",
    "WAU": "AUDI", "WA1": "AUDI", "TRU": "AUDI",
    "WVW": "VOLKSWAGEN", "WVG": "VOLKSWAGEN", "9BW": "VOLKSWAGEN", "8AW": "VOLKSWAGEN", "3VW": "VOLKSWAGEN",
    "JHM": "HONDA", "SHH": "HONDA", "93H": "HONDA", "1HG": "HONDA", "2HG": "HONDA",
    "WBA": "BMW", "WBS": "BMW", "WBX": "BMW", "WBY": "BMW",
    "988": "JEEP", "1C4": "JEEP", "1J4": "JEEP",
    "SAL": "LAND ROVER",
    "LZW": "CHEVROLET", "KL": "CHEVROLET", "9BG": "CHEVROLET", "8AG": "CHEVROLET", "1G1": "CHEVROLET",
    "JS": "SUZUKI", "MA3": "SUZUKI", "TSM": "SUZUKI",
}

_VIN_CHARS = re.compile(r"^[A-HJ-NPR-Z0-9]+$")


def brand_from_vin(vin: str) -> str | None:
    vin = vin.upper()
    for length in (3, 2):
        brand = WMI_BRANDS.get(vin[:length])
        if brand:
            return brand
    return None


def brand_from_text(*texts: str) -> str | None:
    for text in texts:
        lowered = text.lower()
        # Longest alias first so "mercedes benz" wins over "mercedes".
        for alias in sorted(BRAND_ALIASES, key=len, reverse=True):
            if re.search(rf"\b{re.escape(alias)}\b", lowered):
                return BRAND_ALIASES[alias]
    return None


def is_brazilian_vin(vin: str) -> bool:
    """Brazil's VIN region codes are 9A-9E and 90-99."""
    return len(vin) >= 2 and vin[0] == "9" and vin[1] in "ABCDE0123456789"


def check_vin(vin: str) -> list[str]:
    """Problems that make a VIN unusable. An empty list means it looks valid."""
    problems = []
    if len(vin) != 17:
        problems.append(f"VIN has {len(vin)} characters; a VIN must have 17.")
    if not _VIN_CHARS.match(vin.upper()):
        problems.append("VIN contains characters a VIN never has (I, O, Q or symbols).")
    return problems


@dataclass(frozen=True)
class Route:
    catalog: CatalogInfo | None
    warnings: list[str]


def route(card: Card) -> Route:
    """Pick the catalog for a card. Warnings explain any disagreement."""
    warnings: list[str] = []
    by_vin = brand_from_vin(card.vin)
    by_vehicle = brand_from_text(card.vehicle)
    by_heading = brand_from_text(card.heading)
    brand = by_vin or by_vehicle or by_heading

    stated = by_vehicle or by_heading
    if by_vin and stated and by_vin != stated:
        warnings.append(f"The card says {stated}, but the VIN is a {by_vin}; using {by_vin}.")
    if by_heading and by_vehicle and by_heading != by_vehicle:
        warnings.append(f"Card filed under {card.heading!r} but the vehicle is a {by_vehicle}.")

    if brand is None:
        warnings.append("Could not tell the brand from the VIN or the card.")
        return Route(None, warnings)

    catalog = CATALOGS[brand]
    if brand == "JEEP" and (is_brazilian_vin(card.vin) or "brasil" in card.notes.lower()):
        catalog = CatalogInfo("JEEP", "Jeep", "Jeep Brasil Dealer (EPER)", "eper", submenu="Brasil (EPER)")
    if catalog.playbook == "unknown":
        warnings.append(f"The {brand} catalog has not been mapped yet; the agent will explore it.")
    return Route(catalog, warnings)
