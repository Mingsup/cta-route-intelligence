import pytest
from src.timetable import headways, normalize_departures


def test_midnight_departures():
    assert headways(["23:50", "00:10"]) == [20]


def test_invalid_timetable():
    with pytest.raises(ValueError, match="at least one"):
        normalize_departures([])
    with pytest.raises(ValueError, match="unique"):
        normalize_departures(["06:00", "06:00"])

