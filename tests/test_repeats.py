from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tv_repeats import Showing, airings, channel_report, show_report

BEGIN = datetime(2026, 12, 1, tzinfo=timezone.utc)


def on(key: str | None, hours: float, channel: str = "Six", *, length: float = 1, title: str = "The Dock", new: bool | None = None, repeat: bool = False) -> Showing:
    start = BEGIN + timedelta(hours=hours)
    return Showing(key, title, channel, start, start + timedelta(hours=length), new, repeat)


def test_showings_together_are_one_airing() -> None:
    got = airings([on("a", 20), on("a", 20, "Six HD"), on("a", 20.1, "Six Wales", new=True), on("a", 26, "Seven")])
    assert [(a.start.hour, a.channels) for a in got] == [(20, ("Six", "Six HD", "Six Wales")), (2, ("Seven",))] and got[0].new and not got[1].new


def test_a_channel_an_hour_later_is_no_repeat() -> None:
    for name in ("Six +1", "Six+1", "Six Plus 1"):
        assert len(airings([on("a", 20), on("a", 21, name)])) == 1
        # But a showing of its own is, and so is one when the first is not held.
        assert len(airings([on("a", 20), on("a", 23, name)])) == 2 and len(airings([on("a", 21, name)])) == 1
    assert len(airings([on("a", 20), on("a", 22, "Six +2")])) == 1 and len(airings([on("a", 20), on("a", 21, "Seven")])) == 2


def test_a_show() -> None:
    d = show_report([on("a", 20, new=True), on("a", 30, "Seven"), on("a", 20 + 24 * 9, "Seven"), on("b", 44, new=True), on("b", 44 + 72, "Seven"), on("c", 68), on(None, 5)])
    assert (d["listed"], d["airings"], d["episodes"], d["without_an_episode"], d["new"]) == (7, 6, 3, 1, 2)
    assert d["times"] == [{"times": 1, "episodes": 1}, {"times": 2, "episodes": 1}, {"times": 3, "episodes": 1}]
    assert d["a_repeat_comes"] == {"times": 3, "after_hours": 72, "within_a_day": 1, "within_a_week": 1, "later": 1}
    assert d["channels"] == [{"channel": "Seven", "first": 0, "again": 3}, {"channel": "Six", "first": 3, "again": 0}] and d["most"][0]["key"] == "a"


def test_a_channel() -> None:
    d = channel_report([on("a", 8), on("a", 20), on("b", 21, length=2), on(None, 23, title="News"), on("c", 24, repeat=True), on(None, 25, new=True, title="Match")], timezone.utc)
    assert (d["hours"], d["repeat_pct"], d["first_pct"], d["unknown_pct"]) == (7, 28.6, 57.1, 14.3)
    assert [(p["part"], p["hours"]) for p in d["parts"]] == [("night", 2), ("morning", 1), ("evening", 4)]
    assert d["most"] == [{"title": "The Dock", "hours": 2, "repeats": 2, "times": 4}]


def test_the_same_evening_held_twice_counts_once() -> None:
    d = channel_report([on("a", 8, length=2), on("a", 8, length=2), on("b", 9, length=2), on("c", 9.5, length=0.5)], timezone.utc)
    assert d["hours"] == 3 and d["repeat_pct"] == 0


def test_nothing() -> None:
    assert show_report([])["airings"] == 0 and channel_report([])["repeat_pct"] is None
