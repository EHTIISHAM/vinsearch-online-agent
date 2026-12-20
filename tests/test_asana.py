import xml.etree.ElementTree as ET

import pytest

from vin_agent.asana import (AsanaError, AsanaResultSink, Columns, add_codes, card_from_task, find_sections,
                             html_to_text, target_column)
from vin_agent.cards import Card, Part
from vin_agent.results import CardResult, PartResult

# Shaped like the cards on the shop's board: one bullet list per part, or typed "•" lines.
LISTS = ("<body>#tag1\nAudi Q3 2014 WAUZZZ8U4ER255083\n"
         "<ul><li>FENDER DELANTERO RH (TEXTURIZADO)</li></ul>"
         "<ul><li>MOLDURA DE PUERTA DELANTERA RH (TEXTURIZADO)</li></ul>"
         "<ul><li>COBERTOR PLASTICO RH LATERAL DE GUARDAFANGO METALICO</li></ul></body>")
TYPED = ("<body>#tag2 #tag3\nrenault sandero 2015 9FBBSRADDFM668985\n\n"
         "• FUNDA PLASTICA DE PARACHOQUE DEL\n\n• BICEL CROMADO CENTRAL DE MASCARA\n\n"
         "• COBERTOR DE GUARDAFANGO DEL LH</body>")
ONE_LIST = ("<body>#tag4\nrenault duster 2015 9FBHSRAJNFM668086\n"
            "<ul><li>PARACHOQUE TRASERO</li><li>SOPORTE &amp; GUIA DE PARACHOQUE</li></ul></body>")


def task(html_notes, gid="111", name="Varios q3 1234ABC"):
    return {"gid": gid, "name": name, "html_notes": html_notes, "permalink_url": f"https://asana/{gid}"}


def result(card, *parts):
    return CardResult(card, "ETKA Audi", list(parts))


def found(name, code):
    return PartResult(part_name=name, status="FOUND", code=code)


def lines_after_vin(rich):
    lines = [line.strip() for line in html_to_text(rich).splitlines() if line.strip()]
    return lines[2:]


def assert_valid(rich):
    ET.fromstring(rich)  # Asana refuses markup that is not well formed


def test_card_from_a_task_with_bullet_lists():
    card = card_from_task(task(LISTS), 1)
    assert (card.vehicle, card.vin, card.source_id, card.title) == (
        "Audi Q3 2014", "WAUZZZ8U4ER255083", "111", "Varios q3 1234ABC")
    assert [p.name for p in card.parts] == ["FENDER DELANTERO RH (TEXTURIZADO)",
                                           "MOLDURA DE PUERTA DELANTERA RH (TEXTURIZADO)",
                                           "COBERTOR PLASTICO RH LATERAL DE GUARDAFANGO METALICO"]
    assert card.heading == "" and card.notes == ""  # the #tags are not hints for the catalog


def test_card_from_a_task_with_typed_bullets_and_known_codes():
    rich = TYPED.replace("DEL\n\n• BICEL", "DEL\ncodigo 835349012R\n\n• BICEL")
    card = card_from_task(task(rich), 2)
    assert card.vin == "9FBBSRADDFM668985" and card.vehicle == "renault sandero 2015"
    assert [p.name for p in card.parts] == ["FUNDA PLASTICA DE PARACHOQUE DEL", "BICEL CROMADO CENTRAL DE MASCARA",
                                           "COBERTOR DE GUARDAFANGO DEL LH"]
    assert card.parts[0].expected_code == "835349012R"


def test_card_without_a_vin_keeps_the_title_and_an_empty_vin():
    card = card_from_task(task("<body>#x\nfarol duster\n• FARO DEL LH</body>", name="FAROL duster"), 3)
    assert card.vin == "" and card.vehicle == "FAROL duster" and card.parts == []


def test_codes_go_under_each_bullet_list():
    card = card_from_task(task(LISTS), 1)
    new, unplaced = add_codes(LISTS, [found(card.parts[0].name, "0U1365005 4U8"),
                                      PartResult(card.parts[1].name, "DOUBT", "0U1365257L", ["0U1365257M"]),
                                      PartResult(card.parts[2].name, "NOT_FOUND")])
    assert not unplaced
    assert_valid(new)
    assert lines_after_vin(new) == [
        "• FENDER DELANTERO RH (TEXTURIZADO)", "codigo 0U1365005 4U8",
        "• MOLDURA DE PUERTA DELANTERA RH (TEXTURIZADO)", "codigo 0U1365257L (DUDA, otras opciones: 0U1365257M)",
        "• COBERTOR PLASTICO RH LATERAL DE GUARDAFANGO METALICO", "codigo: NO ENCONTRADO en el catalogo"]
    assert new.startswith("<body>#tag1\nAudi Q3 2014 WAUZZZ8U4ER255083\n<ul><li>FENDER")


def test_codes_go_under_typed_bullets():
    card = card_from_task(task(TYPED), 1)
    new, unplaced = add_codes(TYPED, [found(p.name, f"CODE{i}") for i, p in enumerate(card.parts)])
    assert not unplaced
    assert_valid(new)
    assert lines_after_vin(new) == ["• FUNDA PLASTICA DE PARACHOQUE DEL", "codigo CODE0",
                                    "• BICEL CROMADO CENTRAL DE MASCARA", "codigo CODE1",
                                    "• COBERTOR DE GUARDAFANGO DEL LH", "codigo CODE2"]


def test_one_list_with_several_bullets_is_split_under_each_part():
    card = card_from_task(task(ONE_LIST), 1)
    assert card.parts[1].name == "SOPORTE & GUIA DE PARACHOQUE"
    new, _ = add_codes(ONE_LIST, [found(card.parts[0].name, "065349012R"), found(card.parts[1].name, "A&B 1")])
    assert_valid(new)
    assert lines_after_vin(new) == ["• PARACHOQUE TRASERO", "codigo 065349012R",
                                    "• SOPORTE & GUIA DE PARACHOQUE", "codigo A&B 1"]


def test_a_part_missing_from_the_description_is_added_at_the_end():
    new, unplaced = add_codes(TYPED, [found("FARO DEL RH", "475222971R")])
    assert [p.part_name for p in unplaced] == ["FARO DEL RH"]
    assert_valid(new)
    assert html_to_text(new).rstrip().endswith("Resultados del agente\nFARO DEL RH: codigo 475222971R")


def test_target_column():
    card = Card(1, "", "audi q3", "WAUZZZ8U4ER255083", "", [Part("a"), Part("b")])
    assert target_column(result(card, found("a", "1"), found("b", "2"))) == "found"
    assert target_column(result(card, found("a", "1"), PartResult("b", "DOUBT", "2", ["3"]))) == "partial"
    assert target_column(result(card, found("a", "1"), PartResult("b", "NOT_FOUND"))) == "partial"
    assert target_column(result(card, PartResult("a", "NOT_FOUND"), PartResult("b", "VIN_INVALID"))) == "not_found"
    assert target_column(result(card, PartResult("a", "ERROR", reason="Program error: x"),
                                PartResult("b", "CATALOG_UNAVAILABLE"))) is None
    assert target_column(result(card, PartResult("a", "ERROR", reason="Unknown brand."))) == "not_found"
    assert target_column(result(card)) is None


class FakeAsana:
    def __init__(self, tasks, sections=None):
        self.tasks = {t["gid"]: dict(t) for t in tasks}
        self._sections = sections or [{"gid": "s1", "name": "Pendientes"}, {"gid": "s2", "name": "No encontrados"},
                                      {"gid": "s3", "name": "+- / Encontrados"}, {"gid": "s4", "name": "Encontrados"}]
        self.calls = []

    def sections(self, project_gid):
        return self._sections

    def task(self, gid):
        return self.tasks[gid]

    def set_description(self, gid, html_notes):
        self.calls.append(("describe", gid))
        self.tasks[gid]["html_notes"] = html_notes

    def move_to_section(self, gid, section_gid):
        self.calls.append(("move", gid, section_gid))


def test_watch_skips_a_card_that_was_just_edited():
    from datetime import datetime, timedelta, timezone

    from vin_agent.asana import AsanaCardSource

    now = datetime.now(timezone.utc)
    stamp = lambda s: (now - timedelta(seconds=s)).isoformat().replace("+00:00", "Z")  # noqa: E731

    class Fake(FakeAsana):
        def open_tasks_in_section(self, gid):
            return list(self.tasks.values())

    fake = Fake([task(LISTS, gid="1") | {"modified_at": stamp(30)},
                 task(TYPED, gid="2") | {"modified_at": stamp(600)}])
    assert [c.source_id for c in AsanaCardSource(fake, {"todo": "s1"}, min_quiet_s=120).get_cards()] == ["2"]
    assert len(AsanaCardSource(fake, {"todo": "s1"}).get_cards()) == 2  # a one-off run takes every card


def test_find_sections_by_name_and_a_clear_error_when_one_is_missing():
    fake = FakeAsana([])
    assert find_sections(fake, "p", Columns()) == {"todo": "s1", "found": "s4", "partial": "s3", "not_found": "s2"}
    with pytest.raises(AsanaError, match="Step 2"):
        find_sections(fake, "p", Columns(found="Step 2"))


def test_sink_writes_the_codes_then_moves_the_card(tmp_path):
    fake = FakeAsana([task(LISTS)])
    card = card_from_task(fake.tasks["111"], 1)
    sink = AsanaResultSink(fake, find_sections(fake, "p", Columns()), Columns(), tmp_path)
    sink.write(result(card, *[found(p.name, f"C{i}") for i, p in enumerate(card.parts)]))
    assert fake.calls == [("describe", "111"), ("move", "111", "s4")] and sink.left_in_todo == []
    assert "codigo C2" in html_to_text(fake.tasks["111"]["html_notes"])
    assert "moved to 'Encontrados'" in sink.close()
    assert (tmp_path / "cards.txt").exists()


def test_dry_run_changes_nothing_and_writes_a_preview(tmp_path):
    fake = FakeAsana([task(LISTS)])
    card = card_from_task(fake.tasks["111"], 1)
    sink = AsanaResultSink(fake, find_sections(fake, "p", Columns()), Columns(), tmp_path, dry_run=True)
    sink.write(result(card, found(card.parts[0].name, "0U1365005"), PartResult(card.parts[1].name, "NOT_FOUND"),
                      PartResult(card.parts[2].name, "NOT_FOUND")))
    assert fake.calls == [] and fake.tasks["111"]["html_notes"] == LISTS
    preview = (tmp_path / "asana_preview.txt").read_text(encoding="utf-8")
    assert "-> +- / Encontrados" in preview and "codigo 0U1365005" in preview
    assert "dry run" in sink.close()


def test_a_technical_failure_leaves_the_card_alone(tmp_path):
    fake = FakeAsana([task(LISTS)])
    card = card_from_task(fake.tasks["111"], 1)
    sink = AsanaResultSink(fake, find_sections(fake, "p", Columns()), Columns(), tmp_path)
    sink.write(result(card, *[PartResult(p.name, "ERROR", reason="Program error: boom") for p in card.parts]))
    assert fake.calls == [] and sink.left_in_todo == ["111"]
    assert "left in 'Pendientes'" in sink.close()


def test_an_asana_error_is_reported_and_the_run_goes_on(tmp_path):
    class Failing(FakeAsana):
        def set_description(self, gid, html_notes):
            raise AsanaError("HTTP 403 Forbidden")

    fake = Failing([task(LISTS)])
    card = card_from_task(fake.tasks["111"], 1)
    sink = AsanaResultSink(fake, find_sections(fake, "p", Columns()), Columns(), tmp_path)
    sink.write(result(card, *[found(p.name, "X") for p in card.parts]))
    assert "NOT written to Asana: HTTP 403" in sink.close()
