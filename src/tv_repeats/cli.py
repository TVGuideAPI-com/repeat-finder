"""The tv-repeats command."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Any, Optional

from . import collect
from ._version import __version__
from .api import BASE_URL, Api, ApiError
from .repeats import channel_report, show_report
from .screen import paint, say

FREE_KEY = "https://tvguideapi.com/documentation/free-key"
PLANS = "https://tvguideapi.com/pricing"


class Stop(Exception):
    """Ends the run with a message for the person."""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tv-repeats", description="How often is a TV show repeated, and how much of a channel has been on before?", epilog=f"Needs a TV Guide API key on a paid plan: {PLANS}")
    p.add_argument("--version", action="version", version=f"tv-repeats {__version__}")
    p.add_argument("show", nargs="?", help="a show, in quotes")
    p.add_argument("-c", "--country", required=True, metavar="CC", help="a country by its two letters, such as GB")
    p.add_argument("--channel", action="append", metavar="NAME", help="a channel in place of a show. Give it again to compare several")
    p.add_argument("--days", type=int, default=28, help="how many days back, up to 366 (28)")
    p.add_argument("--to", dest="last", metavar="DATE", help="the last day, as YYYY-MM-DD (yesterday)")
    p.add_argument("-z", "--time-zone", metavar="ZONE", help="days and parts of the day in this zone, such as Europe/London (this computer's)")
    p.add_argument("--json", action="store_true", help="print every figure as JSON, and never ask anything")
    return p


def connect(quiet: bool) -> Api:
    key = os.environ.get("TVG_KEY", "").strip()
    if not key and not quiet and sys.stdin.isatty():
        say(f"A TV Guide API key is needed. Get one: {FREE_KEY}")
        key = getpass.getpass("Paste the key (it stays hidden, and is not kept): ").strip()
    if not key:
        raise Stop(f"No API key. Set TVG_KEY. Get one: {FREE_KEY}")
    return Api(key, base_url=os.environ.get("TVG_BASE_URL", BASE_URL))


def zone(name: Optional[str]) -> Optional[tzinfo]:
    if not name:
        return None
    from zoneinfo import ZoneInfo
    try:
        return ZoneInfo(name)
    except Exception:
        raise Stop(f"{name} is not a time zone this computer knows. They look like Europe/London.") from None


def midnight(day: date, here: Optional[tzinfo]) -> datetime:
    return datetime.combine(day, time.min, here) if here else datetime.combine(day, time.min).astimezone()


def gather(args: argparse.Namespace) -> dict[str, Any]:
    if bool(args.show) == bool(args.channel):
        raise Stop('Name a show, such as tv-repeats "EastEnders" --country GB, or one channel or more with --channel.')
    country = args.country.strip().upper()
    if len(country) != 2 or not country.isalpha():
        raise Stop("A country is two letters, such as GB, US or TH.")
    if not 2 <= args.days <= 366:
        raise Stop("--days is from 2 to 366.")
    here = zone(args.time_zone)
    try:
        last = date.fromisoformat(args.last) if args.last else datetime.now(here or datetime.now().astimezone().tzinfo).date() - timedelta(days=1)
    except ValueError:
        raise Stop(f"{args.last} is not a day. Write it as 2026-10-01.") from None
    begin, end = midnight(last - timedelta(days=args.days - 1), here), midnight(last + timedelta(days=1), here)
    if begin > datetime.now(timezone.utc):
        raise Stop("Those days have not been yet.")
    api = connect(args.json)
    out: dict[str, Any] = {"country": country, "from": (last - timedelta(days=args.days - 1)).isoformat(), "to": last.isoformat(), "days": args.days}
    if args.show:
        key, name, others = collect.show(api, args.show.strip())
        if others and collect.plain(name) != collect.plain(args.show):
            say(f"Taking {name}. Others by that name: {', '.join(others)}.")
        found = collect.of_show(api, key, country, begin, end, say)
        if not found:
            raise Stop(f"{name} was not on in {country} in those days.")
        d = show_report(found)
        for m in d["most"][:5]:
            m["episode"] = collect.episode_name(api, m["key"])
        out.update(show=name, **d)
    else:
        out["channels"] = []
        for want in args.channel:
            key, name = collect.channel(api, want.strip(), country)
            slots = collect.of_channel(api, key, name, begin, end, say)
            if not slots:
                raise Stop(f"No past schedule of {name} is held for those days. For most channels it begins in 2023 or later.")
            out["channels"].append({"channel": name, **channel_report(slots, here)})
    return {**out, "calls": api.calls}


def _p(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.1f}%"


def _hours(h: float) -> str:
    return f"{round(h)} hours" if h < 48 else f"{h / 24:.0f} days"


def show_show(d: dict[str, Any]) -> None:
    print("\n" + paint(d["show"], "blue") + f"   in {d['country']}, {d['from']} to {d['to']}\n")
    if not d["airings"]:
        print(f"  It was on {d['listed']} times, but the guides do not say which episode it was.")
        return
    print(f"  {d['episodes']:,} episodes went out {d['airings']:,} times: {d['airings'] / d['episodes']:.1f} times each.")
    print(f"  {d['new']:,} of those times the guide called it new.\n")
    for t in d["times"]:
        times = {1: "Once", 2: "Twice"}.get(t["times"], f"{t['times']} times" + (" or more" if t["times"] == 5 else ""))
        print(f"  {times:<16} {t['episodes']:>5,} episodes  {'#' * round(40 * t['episodes'] / d['episodes'])}")
    g = d["a_repeat_comes"]
    if g["times"]:
        print(f"\n  A repeat came after {_hours(g['after_hours'])}, the middle one of {g['times']:,}: {g['within_a_day']:,} within a day, {g['within_a_week']:,} within a week, {g['later']:,} later.")
    print(f"\n  {'Channel':<34} {'First':>6} {'Again':>6}")
    for c in d["channels"][:15]:
        print(f"  {c['channel'][:34]:<34} {c['first']:>6,} {c['again']:>6,}")
    if len(d["channels"]) > 15:
        print(f"  and {len(d['channels']) - 15} more")
    most = [m for m in d["most"][:5] if m["times"] > 1]
    if most:
        print("\n  Most often")
        for m in most:
            print(f"  {m['times']:>3} times  {m['episode']}")
    print("\nFirst is the first time an episode went out in these days. It may have been on before them. Channels that show it together count as one")
    print("time, and so does a channel that shows everything an hour later." + (f" {d['without_an_episode']:,} showings are left out: the guide does not say which episode it was." if d["without_an_episode"] else ""))


def show_channels(d: dict[str, Any]) -> None:
    print("\n" + paint("Seen before?", "blue") + f"   {d['country']}, {d['from']} to {d['to']}\n")
    print(f"  {'Channel':<28} {'Hours':>7} {'Repeats':>8} {'First time':>11} {'Not known':>10}")
    for c in d["channels"]:
        print(f"  {c['channel'][:28]:<28} {c['hours']:>7,.0f} {_p(c['repeat_pct']):>8} {_p(c['first_pct']):>11} {_p(c['unknown_pct']):>10}")
        if len(d["channels"]) == 1:
            for p in c["parts"]:
                print(f"    {p['part'].capitalize():<26} {p['hours']:>7,.0f} {_p(p['repeat_pct']):>8} {_p(p['first_pct']):>11} {_p(p['unknown_pct']):>10}")
    for c in d["channels"]:
        if c["most"]:
            print(f"\n  {c['channel']}, most hours of repeats")
            for m in c["most"][:5]:
                print(f"  {m['hours']:>6.1f}  {m['title'][:50]}   {m['repeats']} of {m['times']} showings")
    print("\nA repeat is an episode or film that this channel had already shown in these days, or that its guide calls a repeat. Not known is where")
    print("the guide does not say which episode it was, as with most news. More days find more repeats.")


def main(argv: Optional[list[str]] = None) -> int:
    args = parser().parse_args(argv)
    try:
        done = gather(args)
    except (Stop, collect.NotFound) as e:
        say(f"Stopped: {e}")
        return 1
    except ApiError as e:
        say(f"Stopped: {e}")
        if e.status in (402, 403):
            say(f"Past schedules need a paid plan: {PLANS}")
        return 1
    except KeyboardInterrupt:
        say("\nStopped.")
        return 130
    except OSError as e:
        say(f"Stopped: {e}")
        return 1
    if args.json:
        print(json.dumps(done, indent=2, ensure_ascii=False))
    elif args.show:
        show_show(done)
    else:
        show_channels(done)
    return 0
