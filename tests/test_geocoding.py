import requests
import pytest

from geocoding import GeocodingError, geocode_place


class FakeResponse:
    def __init__(self, json_data, status_code=200):
        self._json_data = json_data
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")

    def json(self):
        return self._json_data


def test_geocode_place_returns_top_result(monkeypatch):
    payload = {
        "results": [
            {"name": "大阪市", "latitude": 34.69, "longitude": 135.50, "country": "日本", "admin1": "大阪府"}
        ]
    }
    monkeypatch.setattr("geocoding.requests.get", lambda *a, **k: FakeResponse(payload))

    result = geocode_place("大阪")

    assert result.name == "大阪市"
    assert result.lat == 34.69
    assert result.lon == 135.50
    assert result.admin1 == "大阪府"


def test_geocode_place_raises_when_no_results(monkeypatch):
    monkeypatch.setattr("geocoding.requests.get", lambda *a, **k: FakeResponse({"results": []}))

    with pytest.raises(GeocodingError):
        geocode_place("存在しない地名")


def test_geocode_place_raises_when_results_key_missing(monkeypatch):
    monkeypatch.setattr("geocoding.requests.get", lambda *a, **k: FakeResponse({}))

    with pytest.raises(GeocodingError):
        geocode_place("存在しない地名")


def test_geocode_place_raises_on_request_exception(monkeypatch):
    def raise_error(*a, **k):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr("geocoding.requests.get", raise_error)

    with pytest.raises(GeocodingError):
        geocode_place("大阪")


def test_geocode_place_raises_on_malformed_result(monkeypatch):
    payload = {"results": [{"name": "大阪市"}]}  # latitude/longitude欠落
    monkeypatch.setattr("geocoding.requests.get", lambda *a, **k: FakeResponse(payload))

    with pytest.raises(GeocodingError):
        geocode_place("大阪")
