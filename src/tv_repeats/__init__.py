"""How often TV programmes are repeated. The sums are in :mod:`tv_repeats.repeats` and need no API."""

from ._version import __version__
from .repeats import Showing, airings, channel_report, show_report

__all__ = ["Showing", "airings", "channel_report", "show_report", "__version__"]
