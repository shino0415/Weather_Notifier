import requests

import pytest

from weather_client import WeatherFetchError, fetch_weather


class FakeResponse:
    def __init__(self, json_data, status_code=200):
        self._json_data = json_data
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")

    def json(self):
        return self._json_data


def _valid_payload():
    return {
        "daily": {
            "weathercode": [1],
            "temperature_2m_max": [30.5],
            "temperature_2m_min": [22.1],
        },
        "hourly": {
            "time": ["2026-08-14T06:00", "2026-08-14T09:00"],
            "precipitation_probability": [10, 40],
        },
    }


def test_fetch_weather_parses_valid_response(monkeypatch):
    monkeypatch.setattr("weather_client.requests.get", lambda *a, **k: FakeResponse(_valid_payload()))

    report = fetch_weather("東京", 35.0, 139.0)

    assert report.location_name == "東京"
    assert report.weather_text == "晴れ"
    assert report.temp_max == 30.5
    assert report.temp_min == 22.1
    assert len(report.hourly) == 2
    assert report.hourly[0].precipitation_prob == 10


def test_fetch_weather_falls_back_to_raw_code_for_unknown_weather_code(monkeypatch):
    payload = _valid_payload()
    payload["daily"]["weathercode"] = [12345]
    monkeypatch.setattr("weather_client.requests.get", lambda *a, **k: FakeResponse(payload))

    report = fetch_weather("東京", 35.0, 139.0)

    assert report.weather_text == "不明な天気コード(12345)"


def test_fetch_weather_raises_on_request_exception(monkeypatch):
    def raise_error(*a, **k):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr("weather_client.requests.get", raise_error)

    with pytest.raises(WeatherFetchError):
        fetch_weather("東京", 35.0, 139.0)


def test_fetch_weather_raises_on_http_error(monkeypatch):
    monkeypatch.setattr("weather_client.requests.get", lambda *a, **k: FakeResponse({}, status_code=500))

    with pytest.raises(WeatherFetchError):
        fetch_weather("東京", 35.0, 139.0)


def test_fetch_weather_raises_on_malformed_response(monkeypatch):
    monkeypatch.setattr("weather_client.requests.get", lambda *a, **k: FakeResponse({"daily": {}}))

    with pytest.raises(WeatherFetchError):
        fetch_weather("東京", 35.0, 139.0)
