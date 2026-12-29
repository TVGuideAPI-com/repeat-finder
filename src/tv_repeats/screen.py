"""What the tool prints."""

from __future__ import annotations

import os
import sys

COLOUR = {"blue": "34", "dim": "90"}


def paint(text: str, colour: str) -> str:
    plain = os.environ.get("NO_COLOR") is not None or not (sys.stderr.isatty() and sys.stdout.isatty())
    return text if plain else f"\033[{COLOUR[colour]}m{text}\033[0m"


def say(text: str = "") -> None:
    """Everything meant for a person goes to stderr, so --json stays clean."""
    print(text, file=sys.stderr, flush=True)
