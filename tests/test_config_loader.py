import datetime

from config_loader import Location, get_today_locations

DEFAULT = {"name": "自宅", "lat": 35.0, "lon": 139.0}


def test_default_location_is_always_included_first():
    locations = get_today_locations(DEFAULT, [], today=datetime.date(2026, 8, 14))

    assert locations == [Location(name="自宅", lat=35.0, lon=139.0)]


def test_temporary_location_included_when_today_within_range():
    temp = [{"name": "大阪", "lat": 34.0, "lon": 135.0, "start_date": "2026-08-10", "end_date": "2026-08-15"}]

    locations = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 14))

    assert locations == [
        Location(name="自宅", lat=35.0, lon=139.0),
        Location(name="大阪", lat=34.0, lon=135.0),
    ]


def test_temporary_location_included_on_range_boundaries():
    temp = [{"name": "大阪", "lat": 34.0, "lon": 135.0, "start_date": "2026-08-10", "end_date": "2026-08-15"}]

    start_day = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 10))
    end_day = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 15))

    assert len(start_day) == 2
    assert len(end_day) == 2


def test_temporary_location_excluded_outside_range():
    temp = [{"name": "大阪", "lat": 34.0, "lon": 135.0, "start_date": "2026-08-10", "end_date": "2026-08-15"}]

    before = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 9))
    after = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 16))

    assert before == [Location(name="自宅", lat=35.0, lon=139.0)]
    assert after == [Location(name="自宅", lat=35.0, lon=139.0)]


def test_temporary_location_with_invalid_dates_is_skipped_not_fatal():
    temp = [
        {"name": "壊れた地点", "lat": 0.0, "lon": 0.0, "start_date": "not-a-date", "end_date": "2026-08-15"},
        {"name": "大阪", "lat": 34.0, "lon": 135.0, "start_date": "2026-08-10", "end_date": "2026-08-15"},
    ]

    locations = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 14))

    assert [loc.name for loc in locations] == ["自宅", "大阪"]


def test_temporary_location_missing_required_key_is_skipped():
    temp = [{"name": "不完全", "lat": 0.0, "lon": 0.0, "start_date": "2026-08-10"}]

    locations = get_today_locations(DEFAULT, temp, today=datetime.date(2026, 8, 14))

    assert [loc.name for loc in locations] == ["自宅"]


def test_none_temporary_locations_is_treated_as_empty():
    locations = get_today_locations(DEFAULT, None, today=datetime.date(2026, 8, 14))

    assert [loc.name for loc in locations] == ["自宅"]
