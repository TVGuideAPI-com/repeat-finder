"""Shows, channels and their past showings from the TV Guide API."""

from __future__ import annotations

import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterator, Optional

from .api import Api
from .repeats import Showing

WINDOW = timedelta(days=28)
"""The API takes 31 days at a time."""


class NotFound(Exception):
    """No such show or channel, said in words for the person."""


def plain(name: str) -> str:
    """A name without accents, capitals, spaces and hyphens."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if c.isalnum()).casefold()


def moment(text: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _closest(rows: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """The API puts the closest first. Of those it gives, one with exactly that name comes before the rest."""
    return sorted((r for r in rows if r.get("id")), key=lambda r: plain(name) != plain(str(r.get("name"))))


def show(api: Api, name: str) -> tuple[str, str, list[str]]:
    """The id and name of a show, and the others it could have been."""
    rows = _closest(list(api.rows("/shows/search", most=1, q=name)), name)
    if not rows:
        raise NotFound(f"No show is called {name}.")
    return str(rows[0]["id"]), str(rows[0].get("name")), [f"{r.get('name')} ({str(r.get('premiered') or 'no year')[:4]})" for r in rows[1:5]]


def channel(api: Api, name: str, country: str) -> tuple[str, str]:
    rows = _closest(list(api.rows("/channels/search", most=1, q=name, country=country)), name)
    if not rows:
        raise NotFound(f"No channel in {country} is called {name}.")
    return str(rows[0]["id"]), str(rows[0].get("name"))


def _windows(first: datetime, last: datetime) -> Iterator[dict[str, str]]:
    while first < last:
        end = min(first + WINDOW, last)
        yield {"from": _time(first), "to": _time(end)}
        first = end


def of_show(api: Api, key: str, country: str, first: datetime, last: datetime, tell: Callable[[str], None]) -> list[Showing]:
    """Every past showing of a show in a country, with the names of the channels."""
    found: dict[str, dict[str, Any]] = {}
    for window in _windows(first, last):
        tell(f"Reading {window['from'][:10]} to {window['to'][:10]}")
        for r in api.rows(f"/shows/{_q(key)}/history", most=500, **window):
            if r.get("country") == country:
                found[str(r.get("listing"))] = r
    if not found:
        return []
    tell("Reading the names of the channels")
    names = {str(r.get("id")): str(r.get("name")) for r in api.rows(f"/countries/{_q(country)}/channels", most=20, limit=500)}
    out = []
    for r in found.values():
        start, stop = moment(r.get("start")), moment(r.get("stop"))
        if start and stop:
            out.append(Showing(r.get("episode_id") or None, str(r.get("title")), names.get(str(r.get("channel")), str(r.get("channel"))), start, stop, r.get("new")))
    return out


def of_channel(api: Api, key: str, name: str, first: datetime, last: datetime, tell: Callable[[str], None]) -> list[Showing]:
    """Everything a channel has shown."""
    found: dict[str, Showing] = {}
    for window in _windows(first, last):
        tell(f"Reading {name}, {window['from'][:10]} to {window['to'][:10]}")
        for r in api.rows(f"/channels/{_q(key)}/history", most=200, **window):
            start, stop = moment(r.get("start")), moment(r.get("stop"))
            if start and stop:
                found[str(r.get("id"))] = slot_of(r, name, start, stop)
    return list(found.values())


def part(r: dict[str, Any], name: str) -> dict[str, Any]:
    """One of the smaller parts of a slot, or an empty one when it has none."""
    held = r.get(name)
    return held if isinstance(held, dict) else {}


def slot_of(r: dict[str, Any], channel: str, start: datetime, stop: datetime) -> Showing:
    episode, film, flags = part(r, "episode"), part(r, "film"), part(r, "flags")
    status = str(part(r, "airing").get("status") or "")
    live = bool(flags.get("live")) or status == "live"
    # Only a film with a number of its own is one. The guide also gives a year for a programme such as the morning news, which is new every day.
    key = episode.get("episode_id") or film.get("imdb")
    new = bool(flags.get("new") or flags.get("premiere") or status in ("new", "premiere") or live)
    return Showing(None if live else key or None, str(r.get("title")), channel, start, stop, new, not live and bool(flags.get("repeat") or status == "repeat"))


def episode_name(api: Api, key: str) -> str:
    """Such as S41 E157, Episode 7012."""
    r = api.get(f"/episodes/{_q(key)}")["data"] or {}
    season, number, name = r.get("season"), r.get("number"), r.get("name")
    return ", ".join(p for p in (f"S{season} E{number}" if season is not None and number is not None else "", str(name or "")) if p) or key


def _time(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(text: Any) -> str:
    return urllib.parse.quote(str(text), safe="")
