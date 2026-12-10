"""logbook — memory as infrastructure, in the shape of an agent distro.

The clone is the install: AGENTS.md is the contract, bin/ is the tooling, skills are the
procedures, and $MEM_HOME is the only state. Nothing here is a service you run forever.
"""
from __future__ import annotations

__version__ = "0.1.0"

from .config import (  # noqa: F401
    COLLECTION,
    SOURCE_DB,
    STATE_FILE,
    STORE,
    mem_home,
)
