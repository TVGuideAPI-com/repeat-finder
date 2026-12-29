"""Counts repeats in a list of showings. Plain sums, with no API.

One evening's episode can stand in a guide ten times over: on the channel, on its HD twin, on every regional version, and an hour
later on the channel that shows everything an hour later. None of those is a repeat. So showings that begin together are one
airing, and the late copies are left out.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from statistics import median
from typing import Any, Iterable, Optional

TOGETHER = timedelta(minutes=12)
"""Showings that begin this close to each other are one airing: guides of the same channel often differ by some minutes."""
LATE = re.compile(r"(?:\+|\bplus\s?)([1-9])\b", re.I)
"""A channel that shows everything some hours later, such as Channel Six +1."""
PARTS = (("night", 0, 6), ("morning", 6, 12), ("afternoon", 12, 18), ("evening", 18, 24))


@dataclass(frozen=True)
class Showing:
    key: Optional[str]
    """The same for every showing of one episode or film. None when the guide does not say which episode it is."""
    title: str
    channel: str
    start: datetime
    stop: datetime
    new: Optional[bool] = None
    """Whether the guide calls it new."""
    repeat: bool = False
    """Whether the guide calls it a repeat."""


@dataclass(frozen=True)
class Airing:
    """One episode going out once, on one channel or on several together."""

    key: str
    title: str
    start: datetime
    channels: tuple[str, ...]
    new: bool


def _late_copy(s: Showing, others: list[Showing]) -> bool:
    late = LATE.search(s.channel)
    if not late:
        return False
    then = s.start - timedelta(hours=int(late[1]))
    return any(o is not s and not LATE.search(o.channel) and abs(o.start - then) <= TOGETHER for o in others)


def airings(showings: Iterable[Showing]) -> list[Airing]:
    """Every episode's airings, in the order they went out."""
    of: dict[str, list[Showing]] = defaultdict(list)
    for s in showings:
        if s.key:
            of[s.key].append(s)
    out = []
    for key, his in of.items():
        his.sort(key=lambda s: (s.start, s.channel))
        group: list[Showing] = []
        kept = [s for s in his if not _late_copy(s, his)]
        for n, s in enumerate(kept):
            group.append(s)
            if n + 1 == len(kept) or kept[n + 1].start - group[0].start > TOGETHER:
                out.append(Airing(key, group[0].title, group[0].start, tuple(dict.fromkeys(g.channel for g in group)), any(g.new for g in group)))
                group = []
    return sorted(out, key=lambda a: (a.start, a.key))


def show_report(showings: Iterable[Showing]) -> dict[str, Any]:
    """How often each episode of a show was on, how soon it came back, and where."""
    held = list(showings)
    found = airings(held)
    of: dict[str, list[Airing]] = defaultdict(list)
    for a in found:
        of[a.key].append(a)
    gaps = [(b.start - a.start).total_seconds() / 3600 for his in of.values() for a, b in zip(his, his[1:])]
    times = Counter(min(len(his), 5) for his in of.values())
    first, again = Counter[str](), Counter[str]()
    for his in of.values():
        for n, a in enumerate(his):
            (again if n else first).update(a.channels)
    return {
        "listed": len(held), "airings": len(found), "episodes": len(of), "without_an_episode": sum(not s.key for s in held), "new": sum(a.new for a in found),
        "times": [{"times": n, "episodes": times[n]} for n in sorted(times)],
        "a_repeat_comes": {"times": len(gaps), "after_hours": round(median(gaps), 1) if gaps else None, "within_a_day": sum(g <= 24 for g in gaps), "within_a_week": sum(24 < g <= 168 for g in gaps), "later": sum(g > 168 for g in gaps)},
        "channels": [{"channel": c, "first": first[c], "again": again[c]} for c in sorted({*first, *again}, key=lambda c: (-first[c] - again[c], c))],
        "most": [{"key": k, "title": his[0].title, "times": len(his), "first": his[0].start.isoformat(), "last": his[-1].start.isoformat()} for k, his in sorted(of.items(), key=lambda x: (-len(x[1]), x[1][0].start))[:10]],
    }


def channel_report(showings: Iterable[Showing], here: Optional[tzinfo] = None) -> dict[str, Any]:
    """How much of a channel's time was a programme that had been on before in these days, or that its guide calls a repeat."""
    slots = sorted(showings, key=lambda s: (s.start, s.stop))
    seen: set[str] = set()
    hours: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    of: dict[str, list[Any]] = {}
    until: Optional[datetime] = None
    for s in slots:
        # Two guides can hold the same evening twice. Only what is not yet filled counts.
        begin = max(s.start, until) if until else s.start
        if s.stop <= begin:
            continue
        until, length = s.stop, (s.stop - begin).total_seconds() / 3600
        what = "repeat" if s.repeat or (s.key and s.key in seen) else "first" if s.key or s.new else "unknown"
        if s.key:
            seen.add(s.key)
        clock = s.start.astimezone(here).hour
        for part in ("all", next(name for name, low, high in PARTS if low <= clock < high)):
            hours[part][what] += length
        row = of.setdefault(s.title, [0.0, 0, 0])
        row[0] += length if what == "repeat" else 0
        row[1] += what == "repeat"
        row[2] += 1

    def line(part: str) -> dict[str, Any]:
        h = hours[part]
        whole = h["repeat"] + h["first"] + h["unknown"]
        return {"part": part, "hours": round(whole, 1), "repeat_pct": _pct(h["repeat"], whole), "first_pct": _pct(h["first"], whole), "unknown_pct": _pct(h["unknown"], whole)}
    return {"slots": len(slots), **line("all"), "parts": [line(p) for p, _, _ in PARTS if p in hours],
            "most": [{"title": t, "hours": round(h, 1), "repeats": n, "times": k} for t, (h, n, k) in sorted(of.items(), key=lambda x: (-x[1][0], x[0])) if n][:10]}


def _pct(a: float, b: float) -> Optional[float]:
    return round(100 * a / b, 1) if b else None
