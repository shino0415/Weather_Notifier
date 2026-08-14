import commands
from geocoding import GeocodeResult, GeocodingError
from storage import StorageError


def test_dispatch_weather_returns_weather_message(monkeypatch):
    monkeypatch.setattr(commands, "load_config", lambda path: {})
    monkeypatch.setattr(commands, "resolve_today_locations", lambda config: ["dummy"])
    monkeypatch.setattr(commands, "build_weather_message", lambda locations: "天気メッセージ")

    assert commands.dispatch("weather", None, {}) == "天気メッセージ"


def test_dispatch_weather_reports_when_all_fetches_fail(monkeypatch):
    monkeypatch.setattr(commands, "load_config", lambda path: {})
    monkeypatch.setattr(commands, "resolve_today_locations", lambda config: [])
    monkeypatch.setattr(commands, "build_weather_message", lambda locations: None)

    assert "失敗" in commands.dispatch("weather", None, {})


def test_dispatch_help_lists_commands():
    result = commands.dispatch("help", None, {})

    assert "/weather" in result
    assert "/travel add" in result
    assert "YYYY-MM-DD" in result


def test_dispatch_unknown_command():
    result = commands.dispatch("unknown", None, {})

    assert "不明なコマンド" in result


def test_dispatch_routes_travel_subcommands(monkeypatch):
    monkeypatch.setattr(commands, "_cmd_travel_add", lambda *a: "added")
    monkeypatch.setattr(commands, "_cmd_travel_remove", lambda *a: "removed")
    monkeypatch.setattr(commands, "_cmd_travel_list", lambda: "listed")

    assert commands.dispatch("travel", "add", {"place_name": "大阪", "start_date": "2026-08-10", "end_date": "2026-08-15"}) == "added"
    assert commands.dispatch("travel", "remove", {"place_name": "大阪"}) == "removed"
    assert commands.dispatch("travel", "list", {}) == "listed"


def test_cmd_travel_add_rejects_invalid_date_format():
    result = commands._cmd_travel_add("大阪", "2026/08/10", "2026-08-15")

    assert "YYYY-MM-DD" in result


def test_cmd_travel_add_rejects_start_after_end():
    result = commands._cmd_travel_add("大阪", "2026-08-15", "2026-08-10")

    assert "開始日は終了日より前" in result


def test_cmd_travel_add_reports_geocoding_failure(monkeypatch):
    def raise_error(place_name):
        raise GeocodingError("見つかりません")

    monkeypatch.setattr(commands, "geocode_place", raise_error)

    result = commands._cmd_travel_add("存在しない地名", "2026-08-10", "2026-08-15")

    assert "地点の解決に失敗" in result


def test_cmd_travel_add_upserts_existing_location(monkeypatch):
    monkeypatch.setattr(
        commands, "geocode_place",
        lambda place_name: GeocodeResult(name="大阪市", lat=34.0, lon=135.0, country="日本", admin1="大阪府"),
    )
    monkeypatch.setattr(
        commands, "load_temporary_locations",
        lambda bucket: [{"name": "大阪市", "lat": 0, "lon": 0, "start_date": "2020-01-01", "end_date": "2020-01-02"}],
    )
    saved = {}
    monkeypatch.setattr(commands, "save_temporary_locations", lambda bucket, locations: saved.update(all=locations))

    result = commands._cmd_travel_add("大阪", "2026-08-10", "2026-08-15")

    assert "追加しました" in result
    assert len(saved["all"]) == 1
    assert saved["all"][0]["start_date"] == "2026-08-10"


def test_cmd_travel_remove_reports_when_not_found(monkeypatch):
    monkeypatch.setattr(commands, "load_temporary_locations", lambda bucket: [])
    monkeypatch.setattr(commands, "geocode_place", lambda place_name: (_ for _ in ()).throw(GeocodingError("x")))

    result = commands._cmd_travel_remove("存在しない")

    assert "見つかりませんでした" in result


def test_cmd_travel_remove_removes_exact_match(monkeypatch):
    monkeypatch.setattr(
        commands, "load_temporary_locations",
        lambda bucket: [{"name": "大阪市", "start_date": "2026-08-10", "end_date": "2026-08-15"}],
    )
    saved = {}
    monkeypatch.setattr(commands, "save_temporary_locations", lambda bucket, locations: saved.update(all=locations))

    result = commands._cmd_travel_remove("大阪市")

    assert "削除しました" in result
    assert saved["all"] == []


def test_find_matching_name_falls_back_to_geocoded_normalization(monkeypatch):
    locations = [{"name": "大阪市", "start_date": "x", "end_date": "y"}]
    monkeypatch.setattr(
        commands, "geocode_place",
        lambda place_name: GeocodeResult(name="大阪市", lat=34.0, lon=135.0, country="日本", admin1=None),
    )

    assert commands._find_matching_name(locations, "Osaka") == "大阪市"


def test_cmd_travel_list_reports_when_empty(monkeypatch):
    monkeypatch.setattr(commands, "load_temporary_locations", lambda bucket: [])

    assert "ありません" in commands._cmd_travel_list()


def test_cmd_travel_list_shows_entries(monkeypatch):
    monkeypatch.setattr(
        commands, "load_temporary_locations",
        lambda bucket: [{"name": "大阪市", "start_date": "2026-08-10", "end_date": "2026-08-15"}],
    )

    result = commands._cmd_travel_list()

    assert "大阪市" in result
    assert "2026-08-10" in result


def test_cmd_travel_list_reports_storage_error(monkeypatch):
    def raise_error(bucket):
        raise StorageError("boom")

    monkeypatch.setattr(commands, "load_temporary_locations", raise_error)

    assert "読み込みに失敗" in commands._cmd_travel_list()
