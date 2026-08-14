import weather_service
from config_loader import Location
from storage import StorageError
from weather_client import HourlyForecast, WeatherFetchError, WeatherReport


CONFIG = {
    "default_location": {"name": "自宅", "lat": 35.0, "lon": 139.0},
    "temporary_locations": [
        {"name": "config由来", "lat": 1.0, "lon": 1.0, "start_date": "2000-01-01", "end_date": "2099-01-01"}
    ],
}


def _report(name):
    return WeatherReport(
        location_name=name,
        weather_text="晴れ",
        temp_max=30.0,
        temp_min=20.0,
        hourly=[HourlyForecast(time="2026-08-14T06:00", precipitation_prob=10)],
    )


def test_resolve_today_locations_falls_back_to_config_when_gcs_unset(monkeypatch):
    monkeypatch.setattr(weather_service, "GCS_BUCKET_NAME", None)

    locations = weather_service.resolve_today_locations(CONFIG)

    assert [loc.name for loc in locations] == ["自宅", "config由来"]


def test_resolve_today_locations_uses_gcs_when_configured(monkeypatch):
    monkeypatch.setattr(weather_service, "GCS_BUCKET_NAME", "my-bucket")
    gcs_locations = [{"name": "GCS由来", "lat": 2.0, "lon": 2.0, "start_date": "2000-01-01", "end_date": "2099-01-01"}]
    monkeypatch.setattr(weather_service, "load_temporary_locations", lambda bucket: gcs_locations)

    locations = weather_service.resolve_today_locations(CONFIG)

    assert [loc.name for loc in locations] == ["自宅", "GCS由来"]


def test_resolve_today_locations_falls_back_to_config_on_gcs_error(monkeypatch):
    monkeypatch.setattr(weather_service, "GCS_BUCKET_NAME", "my-bucket")

    def raise_error(bucket):
        raise StorageError("boom")

    monkeypatch.setattr(weather_service, "load_temporary_locations", raise_error)

    locations = weather_service.resolve_today_locations(CONFIG)

    assert [loc.name for loc in locations] == ["自宅", "config由来"]


def test_build_weather_message_skips_failed_location_but_continues(monkeypatch):
    def fake_fetch(name, lat, lon):
        if name == "壊れた地点":
            raise WeatherFetchError("boom")
        return _report(name)

    monkeypatch.setattr(weather_service, "fetch_weather", fake_fetch)

    message = weather_service.build_weather_message(
        [Location(name="壊れた地点", lat=0, lon=0), Location(name="東京", lat=35, lon=139)]
    )

    assert message is not None
    assert "東京" in message
    assert "壊れた地点" not in message


def test_build_weather_message_returns_none_when_all_locations_fail(monkeypatch):
    def raise_error(name, lat, lon):
        raise WeatherFetchError("boom")

    monkeypatch.setattr(weather_service, "fetch_weather", raise_error)

    message = weather_service.build_weather_message([Location(name="東京", lat=35, lon=139)])

    assert message is None
