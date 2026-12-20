"""Settings, read from environment variables or a local .env file (never from code)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

if os.environ.get("VIN_AI_HOME"):  # another folder for settings, results and the Chrome profile
    PROJECT_ROOT = Path(os.environ["VIN_AI_HOME"]).resolve()
elif getattr(sys, "frozen", False):
    # The desktop app (VIN-AI.exe): settings, results and the Chrome profile live in the user's
    # own app-data folder, so the .exe can sit anywhere and a newer .exe keeps them.
    PROJECT_ROOT = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "VIN-AI"
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = Path(__file__).resolve().parent / "knowledge"
ENV_FILE = PROJECT_ROOT / ".env"
CHROME_PROFILE_DIR = PROJECT_ROOT / ".chrome-profile"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    model: str
    thinking_level: str
    cdp_url: str
    epc_url_hint: str
    max_steps_per_case: int
    wrap_up_after_steps: int
    type_delay_ms: int
    settle_seconds: float
    auto_language_ok: bool
    auto_keyboard_en: bool
    output_dir: Path
    asana_token: str | None = None
    asana_project_gid: str | None = None
    asana_columns: tuple[str, str, str, str] = ("Pendientes", "Encontrados", "+- / Encontrados", "No encontrados")
    watch_minutes: float = 5.0
    epc_start_url: str = "https://login.vinsearch.online/portal/webclient/#/desktop"


def load_settings(override: bool = False) -> Settings:
    """override=True: values in .env win over the process environment (the app re-reads the
    file after its Settings window saved it)."""
    load_dotenv(ENV_FILE, override=override)
    return Settings(
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
        model=os.environ.get("VIN_AGENT_MODEL", "gemini-3.8-flash"),
        # How long the model thinks before each action. Higher = slower; "low" keeps steps quick.
        thinking_level=os.environ.get("THINKING_LEVEL", "low").upper(),
        cdp_url=os.environ.get("CHROME_CDP_URL", "http://127.0.0.1:9222"),
        epc_url_hint=os.environ.get("EPC_URL_HINT", "vinsearch").lower(),
        max_steps_per_case=int(os.environ.get("MAX_STEPS_PER_CASE", "80")),
        # From this step on the agent is told to report its best answer now (0 = never).
        wrap_up_after_steps=int(os.environ.get("WRAP_UP_AFTER_STEPS", "55")),
        type_delay_ms=int(os.environ.get("TYPE_DELAY_MS", "120")),
        # The remote screen lags: wait before each screenshot so it shows the result of the action.
        settle_seconds=float(os.environ.get("SETTLE_SECONDS", "1.5")),
        # Press OK on the catalog language dialog (English selected) without a Gemini step.
        auto_language_ok=os.environ.get("AUTO_LANGUAGE_OK", "1").strip().lower() not in ("0", "no", "false"),
        # Switch the remote keyboard from RU to EN (label next to the VinSearch logo) before typing.
        auto_keyboard_en=os.environ.get("AUTO_KEYBOARD_EN", "1").strip().lower() not in ("0", "no", "false"),
        output_dir=PROJECT_ROOT / os.environ.get("OUTPUT_DIR", "output"),
        # Asana (blocks 1 and 3): a personal access token and the project with the cards.
        asana_token=os.environ.get("ASANA_TOKEN", "").strip() or None,
        asana_project_gid=os.environ.get("ASANA_PROJECT_GID", "").strip() or None,
        # Board columns: to do, all found, partly found / doubt, nothing found.
        asana_columns=(
            os.environ.get("ASANA_COLUMN_TODO", "Pendientes"),
            os.environ.get("ASANA_COLUMN_FOUND", "Encontrados"),
            os.environ.get("ASANA_COLUMN_PARTIAL", "+- / Encontrados"),
            os.environ.get("ASANA_COLUMN_NOT_FOUND", "No encontrados"),
        ),
        # The app's Asana agent looks for new cards this often.
        watch_minutes=_positive_float(os.environ.get("WATCH_MINUTES"), 5.0),
        # The page the app's "Open Chrome" button opens.
        epc_start_url=os.environ.get("EPC_START_URL") or "https://login.vinsearch.online/portal/webclient/#/desktop",
    )


def _positive_float(text: str | None, default: float) -> float:
    try:
        value = float(text or "")
    except ValueError:
        return default
    return value if value > 0 else default


def _env_value(value: str) -> str:
    """A value as python-dotenv reads it back unchanged (quoted only when it has to be)."""
    value = " ".join(value.splitlines()).strip()
    if not any(c in value for c in "#'\"\\"):
        return value
    if "'" not in value:
        return f"'{value}'"
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def save_env(values: dict[str, str], path: Path | None = None) -> None:
    """Write these settings into the .env file: an existing KEY= line is replaced in place,
    a new key is added at the end; comments and every other line stay as they are.

    UTF-8 without a BOM (a BOM would hide the first key from python-dotenv).
    """
    path = path or ENV_FILE
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    seen = set()
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.lstrip().startswith("#") and key in values:
            lines[i] = f"{key}={_env_value(values[key])}"
            seen.add(key)
    lines += [f"{key}={_env_value(value)}" for key, value in values.items() if key not in seen]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
