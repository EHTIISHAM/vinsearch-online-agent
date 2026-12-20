"""Blocks 1 and 3 with Asana: read the cards from a project and write the codes back.

Block 1: every open task in the "to do" column (Pendientes) is a card. Its description holds
  optional #tags, the vehicle + VIN line, and one part per line or bullet.
Block 3: the code goes under each part in the description ("codigo ..."), like the shop does by
  hand, then the task moves to a column by outcome:
    every part FOUND                         -> Encontrados
    no part got a code                       -> No encontrados
    anything in between (DUDA, some missing) -> +- / Encontrados
  A card that failed for a technical reason (program error, catalog not available) is not
  touched and stays in Pendientes, so the next run tries it again.

It talks to the Asana REST API with a personal access token (ASANA_TOKEN in .env), using only
the standard library.
"""

from __future__ import annotations

import html
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .cards import _CODE_RE, _SEPARATOR_RE, Card, Part, _find_vin, _first_code_token, normalize_code
from .results import CardResult, PartResult, TxtResultSink, part_code_line

log = logging.getLogger(__name__)

API_URL = "https://app.asana.com/api/1.0"
TASK_FIELDS = "name,html_notes,permalink_url,completed,modified_at"
RETRY_DELAYS_S = (2, 5, 15, 30)


class AsanaError(RuntimeError):
    pass


# --- The API -----------------------------------------------------------------------------------

class AsanaClient:
    """The few Asana calls the agent needs. Retries rate limits and network drops."""

    def __init__(self, token: str, timeout_s: float = 30):
        if not token:
            raise AsanaError("The Asana token is not set (Settings in the app, or ASANA_TOKEN in .env).")
        self._token = token
        self._timeout = timeout_s

    def _request(self, method: str, path: str, params: dict | None = None, body: dict | None = None) -> dict:
        url = API_URL + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps({"data": body}).encode("utf-8") if body is not None else None
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(len(RETRY_DELAYS_S) + 1):
            last = attempt == len(RETRY_DELAYS_S)
            request = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=self._timeout) as response:
                    text = response.read().decode("utf-8")
                    return json.loads(text) if text else {}
            except urllib.error.HTTPError as e:
                detail = _error_text(e.read().decode("utf-8", "replace"))
                if e.code in (429, 500, 502, 503, 504) and not last:
                    wait = float(e.headers.get("Retry-After") or RETRY_DELAYS_S[attempt])
                    log.warning("Asana %s %s: HTTP %d, retrying in %.0f s", method, path, e.code, wait)
                    time.sleep(wait)
                    continue
                raise AsanaError(f"Asana {method} {path} failed: HTTP {e.code} {detail}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if not last:
                    log.warning("Asana %s %s: %s, retrying in %d s", method, path, e, RETRY_DELAYS_S[attempt])
                    time.sleep(RETRY_DELAYS_S[attempt])
                    continue
                raise AsanaError(f"Asana {method} {path} failed: {e}") from None
        raise AsanaError(f"Asana {method} {path} failed")  # not reached

    def _get_all(self, path: str, params: dict) -> list[dict]:
        items: list[dict] = []
        params = {**params, "limit": 100}
        while True:
            page = self._request("GET", path, params)
            items.extend(page.get("data") or [])
            offset = (page.get("next_page") or {}).get("offset")
            if not offset:
                return items
            params["offset"] = offset

    def me(self) -> dict:
        return self._request("GET", "/users/me", {"opt_fields": "name"})["data"]

    def project(self, project_gid: str) -> dict:
        return self._request("GET", f"/projects/{project_gid}", {"opt_fields": "name"})["data"]

    def sections(self, project_gid: str) -> list[dict]:
        return self._get_all(f"/projects/{project_gid}/sections", {"opt_fields": "name"})

    def open_tasks_in_section(self, section_gid: str) -> list[dict]:
        tasks = self._get_all("/tasks", {"section": section_gid, "opt_fields": TASK_FIELDS,
                                         "completed_since": "now"})
        return [t for t in tasks if not t.get("completed")]

    def task(self, task_gid: str) -> dict:
        return self._request("GET", f"/tasks/{task_gid}", {"opt_fields": TASK_FIELDS})["data"]

    def set_description(self, task_gid: str, html_notes: str) -> None:
        self._request("PUT", f"/tasks/{task_gid}", body={"html_notes": html_notes})

    def move_to_section(self, task_gid: str, section_gid: str) -> None:
        self._request("POST", f"/sections/{section_gid}/addTask", body={"task": task_gid})


def _error_text(body: str) -> str:
    try:
        errors = json.loads(body).get("errors") or []
        return "; ".join(e.get("message", "") for e in errors)[:300]
    except (ValueError, AttributeError):
        return body[:300]


# --- The board ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Columns:
    """Column (section) names on the board, from .env."""
    todo: str = "Pendientes"
    found: str = "Encontrados"
    partial: str = "+- / Encontrados"
    not_found: str = "No encontrados"


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip().lower()


def project_gid_from(text: str) -> str | None:
    """The project id from what someone pasted: the number itself or the board's link
    (https://app.asana.com/1/<workspace>/project/<id>/board/... or the older /0/<id>/...)."""
    text = text.strip()
    for pattern in (r"/project/(\d{6,})", r"app\.asana\.com/0/(\d{6,})", r"^(\d{6,})$"):
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


def find_sections(client: AsanaClient, project_gid: str, columns: Columns) -> dict[str, str]:
    """{"todo": gid, "found": gid, ...}; fails with the board's real column names if one is missing."""
    by_name = {_norm(s["name"]): s["gid"] for s in client.sections(project_gid)}
    wanted = {"todo": columns.todo, "found": columns.found, "partial": columns.partial,
              "not_found": columns.not_found}
    missing = [name for name in wanted.values() if _norm(name) not in by_name]
    if missing:
        have = ", ".join(repr(s["name"]) for s in client.sections(project_gid))
        raise AsanaError(f"Column(s) {missing} not found in the Asana project. Its columns are: {have}. "
                         "Set the column names in the app's Settings (Advanced), or ASANA_COLUMN_* in .env.")
    return {key: by_name[_norm(name)] for key, name in wanted.items()}


# --- Block 1: card text -> Card ----------------------------------------------------------------

_BULLET_RE = re.compile(r"^[\s•·●◦▪\-*–]+")


def html_to_text(html_notes: str) -> str:
    """Asana rich text -> plain lines; list items become "• item" lines."""
    text = re.sub(r"<li[^>]*>", "\n• ", html_notes or "")
    text = re.sub(r"</(li|ul|ol|h1|h2|blockquote|pre)>|<br\s*/?>|<hr\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text)


def clean_part_name(line: str) -> str:
    return re.sub(r"\s+", " ", _BULLET_RE.sub("", line)).strip()


def card_from_task(task: dict, case_id: int) -> Card:
    """One task = one card. Lines before the VIN (#tags) are skipped; every line after it is a part."""
    card = Card(case_id=case_id, heading="", vehicle="", vin="", notes="",
                source_id=task["gid"], title=task.get("name", ""), url=task.get("permalink_url", ""))
    seen_vin = False
    for raw in html_to_text(task.get("html_notes", "")).splitlines():
        line = raw.strip()
        if not line or _SEPARATOR_RE.match(line) or line == "•":
            continue
        code_match = _CODE_RE.match(clean_part_name(line))
        if code_match:  # a code already written under a part (e.g. a known answer)
            code = _first_code_token(code_match.group(1))
            if seen_vin and card.parts and code:
                card.parts[-1].expected_code = normalize_code(code)
            continue
        vin_match = _find_vin(line)
        if vin_match and not seen_vin:
            seen_vin = True
            card.vehicle = clean_part_name(line[: vin_match.start()])
            card.vin = vin_match.group(0).upper()
            trailing = line[vin_match.end():].strip()
            card.notes = "; ".join(re.findall(r"\(([^)]*)\)", trailing)) or trailing
            continue
        if vin_match:
            log.warning("Card %r has a second VIN line (%s); it is skipped.", card.title, line)
            continue
        if seen_vin:
            name = clean_part_name(line)
            if name:
                card.parts.append(Part(name=name))
    if not seen_vin:
        card.vehicle = card.title  # check_vin will flag the missing VIN
    return card


def seconds_since_edit(task: dict, now: datetime | None = None) -> float | None:
    stamp = task.get("modified_at")
    if not stamp:
        return None
    edited = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return ((now or datetime.now(timezone.utc)) - edited).total_seconds()


class AsanaCardSource:
    """The open tasks in the "to do" column, top to bottom.

    With min_quiet_s, a card edited less than that many seconds ago is left for the next look:
    someone may still be typing its parts.
    """

    def __init__(self, client: AsanaClient, sections: dict[str, str], min_quiet_s: float = 0):
        self._client = client
        self._sections = sections
        self._min_quiet_s = min_quiet_s

    def get_cards(self) -> list[Card]:
        tasks = self._client.open_tasks_in_section(self._sections["todo"])
        ready = []
        for task in tasks:
            age = seconds_since_edit(task)
            if self._min_quiet_s and age is not None and age < self._min_quiet_s:
                log.info("Asana: %r was edited %.0f s ago; it waits for the next look.", task.get("name"), age)
                continue
            ready.append(task)
        return [card_from_task(task, i) for i, task in enumerate(ready, 1)]


# --- Block 3: results -> description and column -------------------------------------------------

_RETRY_STATUSES = ("ERROR", "CATALOG_UNAVAILABLE")


def _retry_later(part: PartResult) -> bool:
    """A technical failure: the next run should try this part again (an unknown brand will not fix itself)."""
    return part.status in _RETRY_STATUSES and not part.reason.startswith("Unknown brand")


def target_column(result: CardResult) -> str | None:
    """"found", "partial", "not_found", or None to leave the card in the to-do column."""
    parts = result.parts
    if not parts or all(_retry_later(p) for p in parts):
        return None
    if all(p.status == "FOUND" and p.code for p in parts):
        return "found"
    if not any(p.code and p.status in ("FOUND", "DOUBT") for p in parts):
        return "not_found"
    return "partial"


_ENTITY_RE = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[A-Za-z]+);")
_BLOCK_START_RE = re.compile(r"<(ul|ol|h1|h2|blockquote|pre|hr|/body)\b")


def _plain_with_positions(rich: str) -> tuple[str, list[tuple[int, int]]]:
    """The visible text of Asana rich text, and for each character its (start, end) in the markup."""
    chars: list[str] = []
    spans: list[tuple[int, int]] = []
    i = 0
    while i < len(rich):
        c = rich[i]
        if c == "<":
            end = rich.find(">", i)
            i = len(rich) if end < 0 else end + 1
            continue
        if c == "&":
            m = _ENTITY_RE.match(rich, i)
            if m:
                chars.append(html.unescape(m.group(0))[:1] or " ")
                spans.append((i, m.end()))
                i = m.end()
                continue
        chars.append(c)
        spans.append((i, i + 1))
        i += 1
    return "".join(chars), spans


def _insertion(rich: str, end: int, line: str) -> tuple[int, str]:
    """Where and what to insert so `line` sits right under the part that ends at `end`."""
    open_li, close_li = rich.rfind("<li", 0, end), rich.rfind("</li>", 0, end)
    if open_li > close_li:  # the part is a bullet
        close = rich.find("</li>", end)
        if close >= 0:
            after = close + len("</li>")
            rest = rich[after:]
            list_tag = "ol" if rich.rfind("<ol", 0, end) > rich.rfind("<ul", 0, end) else "ul"
            if re.match(r"\s*<li", rest):  # more bullets follow: split the list under this one
                return after, f"</{list_tag}>{line}<{list_tag}>"
            m = re.match(r"\s*</(ul|ol)>", rest)
            if m:
                after += m.end()
                tail = rich[after:]
                sep = "" if tail.startswith(("<", "\n")) else "\n"
                return after, line + sep
    # A plain line ("• PART"): put the code on the next line.
    candidates = [p for p in (rich.find("\n", end),) if p >= 0]
    block = _BLOCK_START_RE.search(rich, end)
    if block:
        candidates.append(block.start())
    point = min(candidates) if candidates else len(rich)
    return point, "\n" + line


def add_codes(rich: str, parts: list[PartResult]) -> tuple[str, list[PartResult]]:
    """The description with a code line under each part; also the parts it could not place."""
    if not rich.strip():
        rich = "<body></body>"
    plain, spans = _plain_with_positions(rich)
    inserts: list[tuple[int, str]] = []
    unplaced: list[PartResult] = []
    pos = 0
    for part in parts:
        words = clean_part_name(part.part_name).split()
        m = None
        if words:
            pattern = r"\s+".join(re.escape(w) for w in words)
            m = re.compile(pattern, re.IGNORECASE).search(plain, pos)
        if not m:
            unplaced.append(part)
            continue
        pos = m.end()
        line = html.escape(part_code_line(part), quote=False)
        inserts.append(_insertion(rich, spans[m.end() - 1][1], line))
    if unplaced:
        extra = "\n<strong>Resultados del agente</strong>\n" + "\n".join(
            html.escape(f"{clean_part_name(p.part_name)}: {part_code_line(p)}", quote=False) for p in unplaced)
        body_end = rich.rfind("</body>")
        inserts.append((body_end if body_end >= 0 else len(rich), extra))
    for point, text in sorted(inserts, key=lambda x: x[0], reverse=True):
        rich = rich[:point] + text + rich[point:]
    return rich, unplaced


class AsanaResultSink:
    """Writes each card's codes into its Asana task and moves it; also keeps the run files as proof.

    With dry_run=True nothing in Asana changes: the planned description and column go to
    asana_preview.txt in the run folder.
    """

    def __init__(self, client: AsanaClient, sections: dict[str, str], columns: Columns, run_dir: Path,
                 dry_run: bool = False):
        self._client = client
        self._sections = sections
        self._columns = columns
        self._files = TxtResultSink(run_dir)
        self._run_dir = run_dir
        self._dry_run = dry_run
        self._report: list[str] = []
        self.left_in_todo: list[str] = []  # task ids that ran but failed for a technical reason

    def _column_name(self, key: str) -> str:
        return getattr(self._columns, key)

    def write(self, result: CardResult) -> None:
        self._files.write(result)
        card = result.card
        label = f"{card.title or card.vehicle} ({card.vin})"
        target = target_column(result)
        if target is None:
            msg = f"{label}: left in {self._columns.todo!r} (technical failure, the next run tries again)"
            log.warning("Asana: %s", msg)
            self._report.append(msg)
            self.left_in_todo.append(card.source_id)
            return
        try:
            task = self._client.task(card.source_id)  # fresh: someone may have edited it meanwhile
            new_html, unplaced = add_codes(task.get("html_notes") or "", result.parts)
            if unplaced:
                log.warning("Asana: %s: could not find %d part(s) in the description; added them at the end.",
                            label, len(unplaced))
            column = self._column_name(target)
            if self._dry_run:
                with open(self._run_dir / "asana_preview.txt", "a", encoding="utf-8") as f:
                    f.write(f"=== {label} -> {column}\n{card.url}\n{html_to_text(new_html).strip()}\n\n")
                msg = f"{label}: would write {len(result.parts)} code line(s) and move to {column!r} (dry run)"
            else:
                self._client.set_description(card.source_id, new_html)
                self._client.move_to_section(card.source_id, self._sections[target])
                msg = f"{label}: codes written, moved to {column!r}"
            log.info("Asana: %s", msg)
            self._report.append(msg)
        except AsanaError as e:
            msg = f"{label}: NOT written to Asana: {e}"
            log.error("Asana: %s", msg)
            self._report.append(msg)
            self.left_in_todo.append(card.source_id)

    def close(self) -> str:
        summary = self._files.close()
        lines = ["", "Asana:" + ("  (dry run: nothing was changed)" if self._dry_run else "")]
        lines += [f"  {line}" for line in self._report] or ["  (no cards)"]
        text = summary + "\n".join(lines) + "\n"
        (self._run_dir / "summary.txt").write_text(text, encoding="utf-8")
        return text
