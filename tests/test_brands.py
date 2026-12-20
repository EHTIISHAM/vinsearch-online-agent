from pathlib import Path

from vin_agent.brands import brand_from_vin, check_vin, route
from vin_agent.cards import TxtCardSource

TEST_FILE = Path(__file__).resolve().parent.parent / "examples" / "sample_cases.txt"

EXPECTED_BRANDS = {
    1: "NISSAN", 2: "NISSAN", 3: "TOYOTA", 4: "KIA", 5: "HYUNDAI", 6: "FORD",
    7: "PEUGEOT", 8: "PEUGEOT", 9: "CITROEN", 10: "PEUGEOT", 11: "MAZDA",
    12: "RENAULT", 13: "RENAULT", 14: "MITSUBISHI", 15: "MERCEDES BENZ", 16: "AUDI",
    17: "VOLKSWAGEN", 18: "HONDA", 19: "LEXUS", 20: "BMW", 21: "JEEP",
    22: "LAND ROVER", 23: "CHEVROLET", 24: "CHEVROLET",
}


def test_every_test_case_routes_to_the_right_brand():
    for card in TxtCardSource(TEST_FILE).get_cards():
        routed = route(card)
        assert routed.catalog is not None, card.case_id
        assert routed.catalog.brand == EXPECTED_BRANDS[card.case_id], card.case_id


def test_peugeot_filed_under_citroen_is_flagged():
    card = {c.case_id: c for c in TxtCardSource(TEST_FILE).get_cards()}[10]
    routed = route(card)
    assert routed.catalog.playbook == "psa"
    assert any("CITROEN" in w for w in routed.warnings)


def test_brazilian_jeep_uses_brasil_eper():
    card = {c.case_id: c for c in TxtCardSource(TEST_FILE).get_cards()}[21]
    assert route(card).catalog.submenu == "Brasil (EPER)"


def test_longest_manufacturer_code_wins():
    assert brand_from_vin("JTJHY00W6L4513744") == "LEXUS"
    assert brand_from_vin("JTDBR32E720227465") == "TOYOTA"
    assert brand_from_vin("JMYXTGA2WKU217554") == "MITSUBISHI"
    assert brand_from_vin("JM7KF4W7AK0424711") == "MAZDA"


def test_check_vin():
    assert check_vin("3N8CP5HD8ZL819083") == []
    assert "16 characters" in check_vin("936CMNFARB534307")[0]
    assert check_vin("3N8CP5HD8ZL81908O")  # letter O is never used in VINs
