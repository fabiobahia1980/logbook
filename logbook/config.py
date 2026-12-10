"""Where logbook keeps its state. One env var: MEM_HOME."""
from __future__ import annotations

import os
from pathlib import Path

COLLECTION = "logbook"
DEFAULT_HOME = "~/.logbook"


def mem_home() -> Path:
    """MEM_HOME, else ~/.logbook. Created lazily by the commands that write."""
    return Path(os.environ.get("MEM_HOME", DEFAULT_HOME)).expanduser()


def store_dir() -> Path:
    return Path(os.environ.get("MEM_STORE", mem_home() / "store")).expanduser()


def source_db() -> Path:
    """The transcript store to mine.

    Default targets Hermes Agent's session database. Any SQLite store exposing
    (messages.id, session_id, role, content, timestamp, tool_name) + (sessions.id, title)
    can be adapted in logbook/sources/ later; the rest of the pipeline is source-agnostic.
    """
    return Path(os.environ.get("MEM_SOURCE_DB", "~/.hermes/state.db")).expanduser()


def state_file() -> Path:
    return mem_home() / "index_state.json"


STORE = store_dir()
SOURCE_DB = source_db()
STATE_FILE = state_file()
