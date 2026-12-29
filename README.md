# How often is a TV show repeated?

Name a show and see how often each episode went out, how soon it came back, and which channels showed it first or again. Or name a channel, and see how much of its time went to programmes it had shown before.

The schedules come from the [TV Guide API](https://tvguideapi.com), which reads TV guides around the world and keeps the past ones. The tool is plain Python with nothing to install beside it.

[TV Guide API](https://tvguideapi.com) · [Get a key](https://tvguideapi.com/documentation/free-key) · [Plans](https://tvguideapi.com/pricing) · [Documentation](https://tvguideapi.com/documentation) · [Support](https://tvguideapi.com/support)

```bash
pip install git+https://github.com/TVGuideAPI-com/repeat-finder
tv-repeats "EastEnders" --country GB
```

## Contents

- [Quick start](#quick-start)
- [What it prints](#what-it-prints)
- [What counts as a repeat](#what-counts-as-a-repeat)
- [Choices](#choices)
- [Use it in your own code](#use-it-in-your-own-code)
- [The API calls it makes](#the-api-calls-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [key](https://tvguideapi.com/documentation/free-key), and set it as `TVG_KEY`, or paste it when asked. It is not kept. Past schedules are on the [paid plans](https://tvguideapi.com/pricing).
2. Ask for a show, or for a channel. Several channels are set side by side:

```bash
tv-repeats "EastEnders" --country GB --days 60
tv-repeats --channel "BBC One" --country GB --time-zone Europe/London
tv-repeats --channel "BBC One" --channel "Channel 4" --country GB
```

When several shows share a name, the tool says which one it took.

Python 3.9 or newer.

## What it prints

This show and these channels are made up:

```text
Harbour   in GB, 2026-11-01 to 2026-11-30

  20 episodes went out 52 times: 2.6 times each.
  20 of those times the guide called it new.

  Twice                8 episodes  ################
  3 times             12 episodes  ########################

  A repeat came after 7 hours, the middle one of 32: 20 within a day, 12 within a week, 0 later.

  Channel                             First  Again
  Seven                                   0     32
  Six                                    20      0
  Six HD                                 20      0

  Most often
    3 times  S3 E12, The Storm
```

For a channel it gives the hours it was on, the share of them that were repeats, by part of the day, and the programmes that filled most of those hours:

```text
  Channel                        Hours  Repeats  First time  Not known
  Six                              672    41.3%       33.9%      24.8%
    Night                          168    72.0%        9.5%      18.5%
    Morning                        168    20.2%       11.3%      68.5%
    Afternoon                      168    49.4%       48.2%       2.4%
    Evening                        168    23.6%       66.6%       9.8%
```

## What counts as a repeat

One episode can stand in a guide ten times for one evening, and a plain count would call nine of them repeats. So:

- **Channels that show it together are one time.** The HD twin and the regional versions begin within minutes of each other.
- **A channel that shows everything an hour later adds nothing.** `Six +1` is left out where the episode was on an hour before.
- **An episode is known by its own number,** not by the name of the show. Two episodes of a quiz are not a repeat, whatever the guide calls them.
- **A film is known by its own number too.** A title and a year are not enough: the morning news has those every day.
- **Where the guide does not say which episode it was, the tool says so.** Those showings are left out for a show, and counted as not known for a channel. That is most news, and many daily programmes.

For a channel, a repeat is an episode or film that it had already shown in the days you asked for, or one that its guide calls a repeat. What it showed long before stays unseen if the guide keeps quiet about it, so the real share is higher, and more days find more repeats. Compare channels over the same days.

## Choices

| Choice | What it does |
|---|---|
| `"Show"` | The show to look at |
| `--country GB` | The country, by its two letters. It has to be given |
| `--channel "BBC One"` | A channel in place of a show. Give it again to compare several |
| `--days 60` | How many days back, up to 366. 28 when left out |
| `--to 2026-06-30` | The last day. Yesterday when left out |
| `--time-zone Europe/London` | Days and parts of the day in this zone, in place of this computer's |
| `--json` | Every figure as JSON |

## Use it in your own code

```python
from datetime import datetime, timedelta, timezone
from tv_repeats import Showing, show_report

start = datetime(2026, 11, 2, 19, 0, tzinfo=timezone.utc)
half_an_hour = timedelta(minutes=30)

showings = [
    # the episode, the title, the channel, start and stop
    Showing("ep_1", "Harbour", "Six", start, start + half_an_hour),
    Showing("ep_1", "Harbour", "Six HD", start, start + half_an_hour),
    Showing("ep_1", "Harbour", "Seven", start + timedelta(hours=30), start + timedelta(hours=30.5)),
]
report = show_report(showings)
report["airings"]                           # 2, since Six and Six HD showed it together
report["a_repeat_comes"]["after_hours"]     # 30.0
```

For anything else in the API, such as what is on now, sport and films, use the [Python client](https://github.com/TVGuideAPI-com/python-sdk) or the [JavaScript client](https://github.com/TVGuideAPI-com/javascript-sdk).

## The API calls it makes

| Call | When |
|---|---|
| [`GET /v1/shows/search`](https://tvguideapi.com/documentation/shows-search) or [`GET /v1/channels/search`](https://tvguideapi.com/documentation/channels-search) | Once for each name |
| [`GET /v1/shows/{id}/history`](https://tvguideapi.com/documentation/shows-id-history) or [`GET /v1/channels/{id}/history`](https://tvguideapi.com/documentation/channels-id-history) | For every 28 days, page after page |
| [`GET /v1/countries/{country}/channels`](https://tvguideapi.com/documentation/countries-country-channels) | For a show: the names of the channels, five hundred a call |
| [`GET /v1/episodes/{id}`](https://tvguideapi.com/documentation/episodes-id) | For a show: the names of the five episodes shown most often |

A show that is on all over the world takes many pages, because its history comes for every country together. Over the minute's limit the tool waits as long as the API asks.

## Questions

**Does it know streaming?** No. It reads TV guides, so it counts what was broadcast.

**How far back can I look?** For most channels the past schedules begin in 2023 or later, and for some in 2010.

**Why does "first" not mean the first time ever?** It is the first time within the days you asked for. An old series that runs every afternoon has a first showing there too. How many were new, by the guide's own word, stands beside it.

**Something is wrong or missing.** For the data or your account, use the [support page](https://tvguideapi.com/support). For this tool, open an [issue](https://github.com/TVGuideAPI-com/repeat-finder/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The data is under the [API's terms](https://tvguideapi.com/terms).
