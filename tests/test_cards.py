from pathlib import Path

from vin_agent.cards import TxtCardSource, normalize_code, parse_test_cases

TEST_FILE = Path(__file__).resolve().parent.parent / "examples" / "sample_cases.txt"


def cards():
    return TxtCardSource(TEST_FILE).get_cards()


def test_reads_all_24_cases_with_one_part_each():
    parsed = cards()
    assert len(parsed) == 24
    assert [c.case_id for c in parsed] == list(range(1, 25))
    assert all(len(c.parts) == 1 for c in parsed)
    assert all(c.parts[0].expected_code for c in parsed)


def test_first_case():
    first = cards()[0]
    assert first.vehicle == "nissan kicks 2020"
    assert first.vin == "3N8CP5HD8ZL819083"
    assert first.parts[0].name == "TAPA DE REMOLQUE"
    assert first.parts[0].expected_code == "837A17RB3H"


def test_code_formats_and_notes():
    by_id = {c.case_id: c for c in cards()}
    assert by_id[11].parts[0].expected_code == "KB0A664G2A"   # "codigo: KB0A664G2A"
    assert by_id[14].parts[0].expected_code == "9558A692"     # "codigo:9558A692"
    assert by_id[16].notes == "local market"                  # from the heading
    assert by_id[17].notes == "Brasil"                        # after the VIN
    assert by_id[6].heading == "SUZUKI replace for FORD"
    assert by_id[7].vin == "936CMNFARB534307"                 # the 16-character VIN is kept


def test_several_parts_per_card():
    text = """1. TOYOTA
toyota hilux 2019 8AJHX8CD3K1103577
STOP TRASERO DERECHO
codigo 020623K133
FAROL LH
"""
    (card,) = parse_test_cases(text)
    assert [p.name for p in card.parts] == ["STOP TRASERO DERECHO", "FAROL LH"]
    assert card.parts[0].expected_code == "020623K133"
    assert card.parts[1].expected_code is None


def test_normalize_code():
    assert normalize_code("19 736 831 05") == "1973683105"
    assert normalize_code("N1WB-17K824-HB7JNV") == "N1WB17K824HB7JNV"
    assert normalize_code("04A 457 492 a") == "04A457492A"


def test_separator_lines_between_cards_are_not_parts():
    from vin_agent.cards import parse_test_cases
    text = ("audi q3 2021 WAUZZZF33M1340409\n\n•  TAPA CUBOS\ncodigo 02A113467\n\n---\n\n"
            "audi q5 2024 WAUZZZFY6R2290045\n\n•  STOP RH\ncodigo 01A457695B\n\n---\n")
    cards = parse_test_cases(text)
    assert [c.vin for c in cards] == ["WAUZZZF33M1340409", "WAUZZZFY6R2290045"]
    assert [[p.name for p in c.parts] for c in cards] == [["•  TAPA CUBOS"], ["•  STOP RH"]]
    assert cards[1].parts[0].expected_code == "01A457695B"


def test_code_line_with_a_word_before_the_code():
    text = "peugeot 2008 2024 936CMNFPARB722201\n\u2022  TAPA DE RETROVISOR RH\ncodigo tapa 195135633T\n"
    cards = parse_test_cases(text)
    assert cards[0].parts[0].expected_code == "195135633T"


def test_code_line_with_a_colour_suffix_after_a_space():
    text = ("audi q5 2024 WAUZZZFY6R2290045\n\u2022  MOLDURA RH (TEXTURIZADO)\ncodigo 01A365259 9B9\n"
            "\u2022  ESPEJO LH\ncodigo 01A369796 GRU\n\u2022  STOP RH\ncodigo 01A457695B (DUDA)\n"
            "\u2022  GUIA DER\ncodigo 01A319571 DER\n")
    parts = parse_test_cases(text)[0].parts
    assert [p.expected_code for p in parts] == ["01A3652599B9", "01A369796GRU", "01A457695B", "01A319571"]
