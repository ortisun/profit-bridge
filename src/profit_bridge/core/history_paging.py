"""Cut a range of trades into pages of a fixed span of time (docs/history-ranges.md).

The DLL answers one history request with every trade of its range, so the
bridge never asks it for more than one window at a time. The number of pages
follows from the dates alone; a client can read them in any order.
"""

from dataclasses import dataclass


class PageOutOfRange(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Window:
    from_time_msc: int
    to_time_msc: int


def total_pages(from_time_msc: int, to_time_msc: int, window_msc: int) -> int:
    return -(-(to_time_msc - from_time_msc) // window_msc)


def page_window(from_time_msc: int, to_time_msc: int, window_msc: int, page: int) -> Window:
    """The window of ``page`` (from 1): the last one ends at ``to_time_msc``."""
    pages = total_pages(from_time_msc, to_time_msc, window_msc)
    if not 1 <= page <= pages:
        raise PageOutOfRange(f"page {page} is outside 1..{pages} of this range")
    start = from_time_msc + (page - 1) * window_msc
    return Window(start, min(start + window_msc, to_time_msc))
