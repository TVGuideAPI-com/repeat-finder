from __future__ import annotations

import json
from typing import Any

import pytest

from tv_repeats import cli

NOVEMBER = ("--country", "gb", "--to", "2026-11-30", "--days", "30", "--time-zone", "UTC")


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(list(args))
    got = capsys.readouterr()
    return code, got.out, got.err


def test_a_show(server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "harbour", *NOVEMBER)
    assert code == 0, err
    # Twenty episodes, each on Six with its twins and once more on Seven. The showings in the US are not among them.
    assert "20 episodes went out 40 times: 2.0 times each." in out and "20 of those times the guide called it new" in out and "Twice" in out
    assert "after 7 hours, the middle one of 20: 20 within a day" in out and "S3 E2, The Storm" in out and "Six +1" not in out and "1 showings are left out" in out and "None" not in out
    assert [q["from"][:10] for p, q in server.asked if p.endswith("history") and "cursor" not in q] == ["2026-11-01", "2026-11-29"]
    d = json.loads(run(capsys, "Harbour", *NOVEMBER, "--json")[1])
    assert d["show"] == "Harbour" and d["channels"][0] == {"channel": "Seven", "first": 0, "again": 20}


def test_a_name_that_several_shows_share(server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "Harb", *NOVEMBER)
    assert code == 0 and "Taking Harbour Watch. Others by that name: Harbour (2015)" in err


def test_a_channel(server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "--channel", "six", *NOVEMBER)
    assert code == 0, err
    # Of five hours a day: the quiz is always a repeat, half the episodes are, 8 of 28 films are, and the news is not known.
    assert "140" in out and "35.0%" in out and "20.0%" in out and "Evening" in out and "Quiz" in out and "News" not in out.split("most hours")[1] and "None" not in out
    d = json.loads(run(capsys, "--channel", "six", *NOVEMBER, "--json")[1])["channels"][0]
    assert (d["hours"], d["repeat_pct"], d["unknown_pct"]) == (140, 35.0, 20.0)


def test_mistakes_are_said_plainly(server: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((["--country", "GB"], "Name a show"), (["x", "--channel", "y", "--country", "GB"], "Name a show"), (["x", "--country", "England"], "two letters"), (["x", "--country", "GB", "--days", "1"], "2 to 366"),
                       (["x", "--country", "GB", "--to", "soon"], "not a day"), (["x", "--country", "GB", "--to", "2999-01-01"], "have not been yet"), (["x", "--country", "GB", "-z", "Mars"], "not a time zone")):
        code, out, err = run(capsys, *args)
        assert code == 1 and not out and said in err and not server.asked, err
    for args, said in ((["Nobody", *NOVEMBER], "No show is called"), (["--channel", "Nine", *NOVEMBER], "No channel in GB"), (["--channel", "Seven", *NOVEMBER], "No past schedule of Seven"), (["Harbour", *NOVEMBER[:3], "2020-01-31"], "was not on in GB")):
        code, _, err = run(capsys, *args)
        assert code == 1 and said in err, err
    server.fail = [(402, {"error": {"code": "upgrade_required", "message": "Not on this plan."}})]
    code, _, err = run(capsys, "Harbour", *NOVEMBER)
    assert code == 1 and "paid plan" in err
    monkeypatch.setenv("TVG_KEY", "")
    assert "No API key" in run(capsys, "x", "--country", "GB", "--json")[2]
