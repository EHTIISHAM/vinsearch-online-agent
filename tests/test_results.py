import json

from vin_agent.cards import Card, Part
from vin_agent.results import CardResult, PartResult, TxtResultSink, format_card_text


def make_result(case_id, status, code, expected, alternatives=()):
    card = Card(case_id, "TOYOTA", "toyota hilux 2019", "8AJHX8CD3K1103577", "",
                [Part("STOP TRASERO DERECHO", expected)])
    part = PartResult("STOP TRASERO DERECHO", status, code, list(alternatives),
                      reason="test", expected_code=expected)
    return CardResult(card, "Toyota Dealer", [part], steps=12, seconds=60)


def test_match_states():
    assert make_result(1, "FOUND", "020623K133", "020623K133").parts[0].match == "MATCH"
    assert make_result(1, "DOUBT", "020623K272", "020623K133", ["020623K133"]).parts[0].match == "IN ALTERNATIVES"
    assert make_result(1, "FOUND", "020623K272", "020623K133").parts[0].match == "MISS"
    assert make_result(1, "NOT_FOUND", None, None).parts[0].match is None


def test_sink_writes_files_and_summary(tmp_path):
    sink = TxtResultSink(tmp_path)
    sink.write(make_result(1, "FOUND", "020623K133", "020623K133"))
    sink.write(make_result(2, "DOUBT", "020623K272", "020623K133", ["020623K133"]))
    summary = sink.close()

    text = (tmp_path / "results.txt").read_text(encoding="utf-8")
    assert "=== Case 1" in text and "=== Case 2" in text
    assert "Alternatives: 020623K133" in text
    lines = (tmp_path / "results.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[1])["parts"][0]["match"] == "IN ALTERNATIVES"
    assert "Best code = expected      1" in summary
    assert "Expected in alternatives  1" in summary
    assert (tmp_path / "summary.txt").exists()

    cards = (tmp_path / "cards.txt").read_text(encoding="utf-8")
    assert cards == (
        "toyota hilux 2019 8AJHX8CD3K1103577\nSTOP TRASERO DERECHO\ncodigo 020623K133\n\n"
        "toyota hilux 2019 8AJHX8CD3K1103577\nSTOP TRASERO DERECHO\n"
        "codigo 020623K272 (DUDA, otras opciones: 020623K133)\n\n"
    )


def test_card_text_without_a_code():
    text = format_card_text(make_result(1, "NOT_FOUND", None, None))
    assert text.strip().splitlines()[-1] == "codigo: NO ENCONTRADO en el catalogo"
