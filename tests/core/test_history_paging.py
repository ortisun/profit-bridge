import pytest

from profit_bridge.core.history_paging import PageOutOfRange, Window, page_window, total_pages


def test_a_range_that_is_not_a_whole_number_of_windows_has_a_shorter_last_page() -> None:
    assert total_pages(0, 150_000, 60_000) == 3
    assert page_window(0, 150_000, 60_000, 3) == Window(120_000, 150_000)


def test_a_range_of_whole_windows_has_no_empty_last_page() -> None:
    assert total_pages(0, 120_000, 60_000) == 2


@pytest.mark.parametrize("page", [0, 4])
def test_a_page_outside_the_range_is_refused(page: int) -> None:
    with pytest.raises(PageOutOfRange):
        page_window(0, 150_000, 60_000, page)
