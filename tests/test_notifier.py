import requests
import pytest

from notifier import NotifyError, format_message, send_discord_notification
from weather_client import HourlyForecast, WeatherReport


def _report(name="東京"):
    hourly = [
        HourlyForecast(time=f"2026-08-14T{h:02d}:00", precipitation_prob=h)
        for h in range(0, 24)
    ]
    return WeatherReport(
        location_name=name, weather_text="晴れ", temp_max=30.0, temp_min=22.0, hourly=hourly
    )


def test_format_message_includes_all_locations():
    message = format_message([_report("東京"), _report("大阪")])

    assert "東京" in message
    assert "大阪" in message


def test_format_message_only_includes_representative_hours():
    message = format_message([_report()])

    for hour in (6, 9, 12, 15, 18, 21):
        assert f"{hour}時:{hour}%" in message
    assert "7時:" not in message


def test_format_message_omits_hourly_line_when_no_hourly_data():
    report = WeatherReport(location_name="東京", weather_text="晴れ", temp_max=30.0, temp_min=22.0, hourly=[])

    message = format_message([report])

    assert "降水確率" not in message


class FakeResponse:
    def __init__(self, status_code=200):
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")


def test_send_discord_notification_succeeds_on_first_try(monkeypatch):
    calls = []
    monkeypatch.setattr("notifier.requests.post", lambda *a, **k: calls.append(1) or FakeResponse())
    monkeypatch.setattr("notifier.time.sleep", lambda *_: None)

    send_discord_notification("https://example.com/webhook", "hello")

    assert len(calls) == 1


def test_send_discord_notification_retries_then_succeeds(monkeypatch):
    attempts = {"count": 0}

    def fake_post(*a, **k):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise requests.ConnectionError("network down")
        return FakeResponse()

    monkeypatch.setattr("notifier.requests.post", fake_post)
    monkeypatch.setattr("notifier.time.sleep", lambda *_: None)

    send_discord_notification("https://example.com/webhook", "hello")

    assert attempts["count"] == 3


def test_send_discord_notification_raises_after_max_retries(monkeypatch):
    def fake_post(*a, **k):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr("notifier.requests.post", fake_post)
    sleep_calls = []
    monkeypatch.setattr("notifier.time.sleep", lambda s: sleep_calls.append(s))

    with pytest.raises(NotifyError):
        send_discord_notification("https://example.com/webhook", "hello")

    assert len(sleep_calls) == 2  # 3回試行・最後の失敗後はsleepしない
