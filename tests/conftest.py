from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest


def slot(day: int, hour: int, title: str, **more: Any) -> dict[str, Any]:
    return {"id": f"ls_{day}_{hour}", "channel": "ch_6", "start": f"2026-11-{day:02}T{hour:02}:00:00Z", "stop": f"2026-11-{day:02}T{hour + 1:02}:00:00Z", "title": title, "flags": {"new": False, "live": False, "repeat": False}, "airing": None, "show": None, "episode": None, "film": None, **more}


def aired(day: int, hour: int, channel: str, episode: str | None, country: str = "GB", new: bool = False) -> dict[str, Any]:
    return {"channel": channel, "country": country, "start": f"2026-11-{day:02}T{hour:02}:00:00Z", "stop": f"2026-11-{day:02}T{hour:02}:30:00Z", "listing": f"ls_{channel}_{day}_{hour}", "episode_id": episode, "title": "Harbour", "new": new}


CHANNELS = [{"id": "ch_7", "name": "Seven"}, {"id": "ch_6h", "name": "Six HD"}, {"id": "ch_6", "name": "Six"}, {"id": "ch_61", "name": "Six +1"}]
SHOWS = [{"id": "sh_w", "name": "Harbour Watch", "premiered": "1999-01-01"}, {"id": "sh_h", "name": "Harbour", "premiered": "2015-02-01"}]
# Every weekday's episode at 19:00 on Six and its twins, and again the next night on Seven.
AIRINGS = [a for d in range(2, 28) if d % 7 not in (0, 1) for a in (aired(d, 19, "ch_6", f"ep_{d}", new=True), aired(d, 19, "ch_6h", f"ep_{d}"), aired(d, 20, "ch_61", f"ep_{d}"), aired(d + 1, 2, "ch_7", f"ep_{d}"), aired(d, 3, "ch_us", f"ep_{d}", "US"))] + [aired(28, 5, "ch_7", None)]
SLOTS = [s for d in range(1, 29) for s in (slot(d, 18, "News", film={"imdb": None, "year": 2026}), slot(d, 19, "Harbour", episode={"episode_id": f"ep_{d // 2}"}), slot(d, 20, "The Match", flags={"live": True}, episode={"episode_id": "ep_1"}), slot(d, 21, "The Long Film", film={"imdb": f"tt{d % 20}", "year": 2011}), slot(d, 22, "Quiz", airing={"status": "repeat"}))]


class Server:
    """A small TV Guide API with made-up schedules, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.fail: list[tuple[int, dict[str, Any]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body = outer.fail.pop(0) if outer.fail else (200, outer.answer(u.path.split("/")[2:], q))
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, parts: list[str], q: dict[str, str]) -> dict[str, Any]:
        if parts[0] == "episodes":
            return {"data": {"episode_id": parts[1], "season": 3, "number": int(parts[1][3:]), "name": "The Storm"}}
        if parts[1] == "search":
            rows = [r for r in (SHOWS if parts[0] == "shows" else CHANNELS) if q["q"].casefold() in str(r["name"]).casefold()]
        elif parts[0] == "countries":
            rows = CHANNELS
        else:
            rows = [r for r in (AIRINGS if parts[0] == "shows" else SLOTS if parts[1] == "ch_6" else []) if q["from"] <= r["start"] < q["to"]]
        n = int(q.get("cursor", "0"))
        return {"data": rows[n:n + 40], "meta": {"next_cursor": str(n + 40) if n + 40 < len(rows) else None}}


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    s = Server()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TVG_KEY", "test")
    monkeypatch.setenv("TVG_BASE_URL", s.url)
    monkeypatch.setattr("tv_repeats.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
    s.http.server_close()
