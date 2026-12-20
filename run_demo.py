"""Runner: cards (TXT test file or Asana) -> VinSearch lookup -> results (files, and Asana).

  python run_demo.py --list              show the cases read from the TXT (no browser, no API)
  python run_demo.py --check             check Chrome, the VinSearch tab, the Gemini key and Asana
  python run_demo.py --cases 1 4 15      run some cases (ranges work too: 1-5)
  python run_demo.py --all               run every case

With Asana (cards from the to-do column, codes written back to each card):
  python run_demo.py --asana --list              show the cards waiting in the to-do column
  python run_demo.py --asana --all --dry-run     run them but change nothing in Asana (preview file)
  python run_demo.py --asana --all               run them and write the codes back
  python run_demo.py --asana --task 1200000000000104   one card, by its Asana id (or link)
  python run_demo.py --asana --watch 5           keep going: look for new cards every 5 minutes
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from vin_agent import control
from vin_agent.brands import check_vin, route
from vin_agent.cards import TxtCardSource
from vin_agent.config import PROJECT_ROOT, load_settings

DEFAULT_INPUT = PROJECT_ROOT / "examples" / "sample_cases.txt"
WATCH_QUIET_S = 120  # in --watch, a card edited less than this ago waits (someone may still be typing)
WATCH_MAX_TRIES = 2  # in --watch, a card that keeps failing for technical reasons is skipped after this
GEMINI_TIMEOUT_MS = 60_000  # one model step normally takes 3-10 s; a stuck request is retried after this


def parse_case_ids(values: list[str]) -> list[int]:
    ids: list[int] = []
    for value in values:
        for chunk in value.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if "-" in chunk:
                start, end = chunk.split("-", 1)
                ids.extend(range(int(start), int(end) + 1))
            else:
                ids.append(int(chunk))
    return ids


class _OwnLogsOnly(logging.Filter):
    """Drop library chatter (HTTP lines, debug noise); keep its warnings and errors."""

    NOISY = ("httpx", "httpcore", "google_genai", "urllib3", "PIL", "asyncio")

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING or not record.name.startswith(self.NOISY)


def setup_logging(log_file: Path | None) -> None:
    handlers: list[logging.Handler] = []
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    handlers.append(console)
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        handlers.append(file_handler)
    for handler in handlers:
        handler.addFilter(_OwnLogsOnly())
    logging.basicConfig(level=logging.DEBUG, handlers=handlers, force=True,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")


def cmd_list(cards) -> int:
    for card in cards:
        routed = route(card)
        catalog = routed.catalog.window if routed.catalog else "?"
        title = f"[{card.title}] " if card.title else ""
        print(f"{card.case_id:>2}. {title}{card.vehicle:<35} {card.vin:<18} -> {catalog}")
        for part in card.parts:
            print(f"      {part.name}  (expected {part.expected_code or '-'})")
        for problem in check_vin(card.vin):
            print(f"      ! {problem}")
        for warning in routed.warnings:
            print(f"      ! {warning}")
    print(f"\n{len(cards)} cases, {sum(len(c.parts) for c in cards)} parts.")
    return 0


def cmd_check(settings) -> int:
    from vin_agent.browser import BrowserSetupError, HorizonBrowser

    ok = True
    try:
        with HorizonBrowser(settings.cdp_url, settings.epc_url_hint) as browser:
            width, height = browser.screen_size()
            shot = settings.output_dir / "check.png"
            shot.parent.mkdir(parents=True, exist_ok=True)
            shot.write_bytes(browser.screen(settle=False).png)
            print(f"[ok] Chrome reached; VinSearch tab found ({width}x{height}). Screenshot: {shot}")
    except BrowserSetupError as e:
        ok = False
        print(f"[!!] {e}")

    for good, message in (check_gemini(settings), check_asana(settings)):
        ok = ok and good is not False
        print(message)
    return 0 if ok else 1


def check_gemini(settings) -> tuple[bool, str]:
    """(works?, a line to show) for the Gemini key and model: one tiny request."""
    if not settings.gemini_api_key:
        return False, "[!!] The Gemini API key is not set (Settings in the app, or GEMINI_API_KEY in .env)."
    from google import genai
    try:
        client = genai.Client(api_key=settings.gemini_api_key,
                              http_options=genai.types.HttpOptions(timeout=GEMINI_TIMEOUT_MS))
        reply = client.models.generate_content(model=settings.model, contents="Reply with the word OK.")
        return True, f"[ok] Gemini key works with model {settings.model}: {(reply.text or '').strip()[:20]}"
    except Exception as e:
        text = str(e)
        if "API_KEY_INVALID" in text or "API key not valid" in text:
            return False, ("[!!] Google does not accept the Gemini API key. "
                           "Copy it again from aistudio.google.com/apikey.")
        return False, f"[!!] Gemini call with model {settings.model} failed: {text[:300]}"


def check_asana(settings) -> tuple[bool | None, str]:
    """(works?, a line to show) for the Asana token, project and columns; None if not set up."""
    if not (settings.asana_token or settings.asana_project_gid):
        return None, ("[--] Asana is not set up (the Asana token and board in the app's Settings, or "
                      "ASANA_TOKEN and ASANA_PROJECT_GID in .env); cards come from the TXT.")
    from vin_agent.asana import AsanaError
    try:
        client, columns, sections = asana_setup(settings)
        me = client.me()
        project = client.project(settings.asana_project_gid)
        waiting = len(client.open_tasks_in_section(sections["todo"]))
        return True, (f"[ok] Asana: signed in as {me.get('name')}; project {project.get('name')!r}; "
                      f"{waiting} card(s) in {columns.todo!r}; all 4 columns found")
    except AsanaError as e:
        if "HTTP 401" in str(e):
            return False, "[!!] Asana does not accept the token. Create a new one and paste it in Settings."
        return False, f"[!!] {e}"


def asana_setup(settings):
    """The Asana client, the column names and the column ids; AsanaError if something is missing."""
    from vin_agent.asana import AsanaClient, AsanaError, Columns, find_sections

    if not settings.asana_project_gid:
        raise AsanaError("The Asana board is not set (its link in the app's Settings, or ASANA_PROJECT_GID in .env: "
                         "the number after /project/ in the board's URL).")
    client = AsanaClient(settings.asana_token or "")
    columns = Columns(*settings.asana_columns)
    return client, columns, find_sections(client, settings.asana_project_gid, columns)


def cmd_run(cards, settings, make_sink=None) -> int:
    from google import genai

    from vin_agent.browser import BrowserSetupError, FatalBrowserError, HorizonBrowser
    from vin_agent.pipeline import _all_parts, process_card
    from vin_agent.results import CardResult, TxtResultSink

    if not settings.gemini_api_key:
        print("The Gemini API key is not set (Settings in the app, or GEMINI_API_KEY in .env).")
        return 1

    run_dir = settings.output_dir / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    setup_logging(run_dir / "run.log")
    log = logging.getLogger("run_demo")
    log.info("Run folder: %s · model %s · %d case(s)", run_dir, settings.model, len(cards))

    # A request that hangs after a dropped connection would block the run forever: time it out
    # (it is then retried like any other failed call).
    client = genai.Client(api_key=settings.gemini_api_key,
                          http_options=genai.types.HttpOptions(timeout=GEMINI_TIMEOUT_MS))
    sink = make_sink(run_dir) if make_sink else TxtResultSink(run_dir)
    try:
        with HorizonBrowser(settings.cdp_url, settings.epc_url_hint, settings.type_delay_ms,
                            settings.settle_seconds) as browser:
            for number, card in enumerate(cards, 1):
                log.info("=== Case %d: %s %s ===", card.case_id, card.vehicle, card.vin)
                control.set_status(f"Working on card {number} of {len(cards)}: {card.title or card.vehicle}")
                started = time.monotonic()
                try:
                    result = process_card(card, browser, client, settings, run_dir)
                except (FatalBrowserError, KeyboardInterrupt):
                    raise
                except Exception as e:  # a bug in one card must not end the whole run
                    log.exception("Case %d failed with a program error; going on with the next case.",
                                  card.case_id)
                    reason = f"Program error: {type(e).__name__}: {str(e)[:200]}"
                    result = CardResult(card, "", _all_parts(card, "ERROR", reason), [reason], 0,
                                        time.monotonic() - started)
                sink.write(result)
                for part in result.parts:
                    log.info("  %s -> %s %s %s", part.part_name, part.status, part.code or "",
                             f"[{part.match}]" if part.match else "")
    except BrowserSetupError as e:
        log.error("%s", e)
        return 1
    except FatalBrowserError as e:
        log.error("%s Results so far are saved.", e)
    except KeyboardInterrupt:
        log.warning("Stopped by the user. Results so far are saved.")
    summary = sink.close()
    print("\n" + summary)
    print(f"Results: {run_dir / 'results.txt'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--list", action="store_true", help="show the parsed test cases")
    action.add_argument("--check", action="store_true", help="check Chrome, VinSearch tab and Gemini key")
    action.add_argument("--cases", nargs="+", metavar="N", help="case numbers to run, e.g. 1 4 15 or 1-5")
    action.add_argument("--all", action="store_true", help="run every case")
    action.add_argument("--task", nargs="+", metavar="ID",
                        help="with --asana: the card(s) to run, by Asana task id or link")
    action.add_argument("--watch", type=float, metavar="MIN",
                        help="with --asana: keep running, looking for new cards every MIN minutes")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="test-case TXT file")
    parser.add_argument("--asana", action="store_true",
                        help="cards from the Asana to-do column; codes written back to each card")
    parser.add_argument("--dry-run", action="store_true",
                        help="with --asana: change nothing in Asana; write the planned changes to asana_preview.txt")
    parser.add_argument("--model", help="Gemini model (default from .env or gemini-3.8-flash)")
    args = parser.parse_args()

    settings = load_settings()
    if args.model:
        from dataclasses import replace
        settings = replace(settings, model=args.model)

    if args.check:
        return cmd_check(settings)
    if (args.watch or args.dry_run or args.task) and not args.asana:
        print("--watch, --task and --dry-run only work with --asana.")
        return 1
    if args.watch and args.dry_run:
        print("--watch cannot be a dry run: the cards would stay in the to-do column and run again and again.")
        return 1

    make_sink = None
    if args.asana:
        from vin_agent.asana import AsanaCardSource, AsanaError, AsanaResultSink
        try:
            client, columns, sections = asana_setup(settings)
            if args.watch:
                return cmd_watch(settings, args.watch)
            cards = AsanaCardSource(client, sections).get_cards()
        except AsanaError as e:
            print(e)
            return 1
        make_sink = lambda run_dir: AsanaResultSink(client, sections, columns, run_dir, dry_run=args.dry_run)  # noqa: E731
        if not cards and not args.list:
            print(f"No cards in the {columns.todo!r} column.")
            return 0
    else:
        cards = TxtCardSource(args.input).get_cards()
    if args.list:
        return cmd_list(cards)

    if args.task:
        import re
        wanted_ids = {re.findall(r"\d{6,}", t)[-1] for t in args.task if re.findall(r"\d{6,}", t)}
        chosen = [c for c in cards if c.source_id in wanted_ids]
        missing = wanted_ids - {c.source_id for c in chosen}
        if missing:
            print(f"Not among the open cards in the to-do column: {sorted(missing)}. Use --asana --list.")
            return 1
        cards = chosen
    if args.cases:
        wanted = set(parse_case_ids(args.cases))
        unknown = wanted - {c.case_id for c in cards}
        if unknown:
            print(f"No such case(s): {sorted(unknown)}. Use --list to see them.")
            return 1
        cards = [c for c in cards if c.case_id in wanted]
    return cmd_run(cards, settings, make_sink)


def cmd_watch(settings, minutes: float) -> int:
    """Run the cards waiting in Asana, then look again every `minutes`, until Ctrl+C (or the
    app's Stop button)."""
    from vin_agent.asana import AsanaCardSource, AsanaError, AsanaResultSink

    tries: dict[str, int] = {}
    print(f"Watching Asana for new cards every {minutes:g} min.")
    try:
        while True:
            control.set_status("Looking for new cards in Asana")
            try:
                client, columns, sections = asana_setup(settings)
                cards = AsanaCardSource(client, sections, min_quiet_s=WATCH_QUIET_S).get_cards()
                waiting = "Waiting for new cards"
            except AsanaError as e:
                print(f"{datetime.now():%H:%M} Asana not reachable: {e}")
                cards = []
                waiting = "Asana not reachable"
            fresh = [c for c in cards if tries.get(c.source_id, 0) < WATCH_MAX_TRIES]
            for card in cards:
                if tries.get(card.source_id) == WATCH_MAX_TRIES:
                    print(f"Skipping {card.title!r}: it failed {WATCH_MAX_TRIES} times; check it by hand.")
                    tries[card.source_id] += 1  # say it once
            if fresh:
                sinks = []

                def make_sink(run_dir):
                    sinks.append(AsanaResultSink(client, sections, columns, run_dir))
                    return sinks[-1]

                cmd_run(fresh, settings, make_sink)
                # Only cards that really ran and failed count; a closed browser counts for nobody.
                for sink in sinks:
                    for task_id in sink.left_in_todo:
                        tries[task_id] = tries.get(task_id, 0) + 1
            else:
                print(f"{datetime.now():%H:%M} no new cards; next look in {minutes:g} min.")
            next_look = datetime.now() + timedelta(minutes=minutes)
            control.set_status(f"{waiting} · next look at {next_look:%H:%M}")
            control.sleep(minutes * 60, wakeable=True)
    except KeyboardInterrupt:
        print("Stopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
