"""
Discordスラッシュコマンド（/weather, /travel）の実処理。
task_worker（Service B）から呼び出される。
"""
from __future__ import annotations

import datetime
from typing import Optional

from config_loader import load_config
from geocoding import GeocodingError, geocode_place
from storage import StorageError, load_temporary_locations, save_temporary_locations
from weather_service import (
    CONFIG_PATH,
    GCS_BUCKET_NAME,
    build_weather_message,
    resolve_today_locations,
)


def dispatch(command: str, subcommand: Optional[str], options: dict) -> str:
    """コマンド名・サブコマンド名・オプションから該当処理を呼び出し、Discordへの返信文字列を返す。"""
    if command == "weather":
        return _cmd_weather()
    if command == "travel":
        if subcommand == "add":
            return _cmd_travel_add(options["place_name"], options["start_date"], options["end_date"])
        if subcommand == "remove":
            return _cmd_travel_remove(options["place_name"])
        if subcommand == "list":
            return _cmd_travel_list()
    if command == "help":
        return _cmd_help()
    return f"不明なコマンドです: /{command} {subcommand or ''}"


def _cmd_help() -> str:
    return (
        "利用できるコマンド一覧:\n"
        "📍 `/weather` — 今日の天気を今すぐ確認する\n"
        "📍 `/travel add <place_name> <start_date> <end_date>` — 一時地点を追加する\n"
        "　　※ `start_date` / `end_date` は `YYYY-MM-DD` 形式で入力してください（例: `2026-08-10`）\n"
        "📍 `/travel remove <place_name>` — 一時地点を削除する\n"
        "📍 `/travel list` — 登録されている一時地点の一覧を表示する\n"
        "📍 `/help` — このコマンド一覧を表示する"
    )


def _cmd_weather() -> str:
    config = load_config(CONFIG_PATH)
    locations = resolve_today_locations(config)
    message = build_weather_message(locations)
    return message or "すべての地点で天気取得に失敗しました。"


def _cmd_travel_add(place_name: str, start_date: str, end_date: str) -> str:
    try:
        start = datetime.date.fromisoformat(start_date)
        end = datetime.date.fromisoformat(end_date)
    except ValueError:
        return "開始日・終了日は YYYY-MM-DD 形式で指定してください。"

    if start > end:
        return "開始日は終了日より前の日付にしてください。"

    try:
        geo = geocode_place(place_name)
    except GeocodingError as e:
        return f"地点の解決に失敗しました: {e}"

    try:
        locations = load_temporary_locations(GCS_BUCKET_NAME)
    except StorageError as e:
        return f"一時地点データの読み込みに失敗しました: {e}"

    # 同名地点が既にあれば上書き（upsert）
    locations = [loc for loc in locations if loc["name"] != geo.name]
    locations.append(
        {
            "name": geo.name,
            "lat": geo.lat,
            "lon": geo.lon,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        }
    )

    try:
        save_temporary_locations(GCS_BUCKET_NAME, locations)
    except StorageError as e:
        return f"一時地点データの保存に失敗しました: {e}"

    return (
        f"一時地点を追加しました。\n"
        f"📍 {geo.name}（緯度{geo.lat}, 経度{geo.lon}）\n"
        f"期間: {start.isoformat()} 〜 {end.isoformat()}"
    )


def _cmd_travel_remove(place_name: str) -> str:
    try:
        locations = load_temporary_locations(GCS_BUCKET_NAME)
    except StorageError as e:
        return f"一時地点データの読み込みに失敗しました: {e}"

    matched_name = _find_matching_name(locations, place_name)
    if matched_name is None:
        return f"該当する一時地点が見つかりませんでした: {place_name}"

    remaining = [loc for loc in locations if loc["name"] != matched_name]

    try:
        save_temporary_locations(GCS_BUCKET_NAME, remaining)
    except StorageError as e:
        return f"一時地点データの保存に失敗しました: {e}"

    return f"一時地点を削除しました: {matched_name}"


def _find_matching_name(locations: list, place_name: str) -> Optional[str]:
    """
    保存済みの一時地点から、指定された名前に該当するものの正式名を探す。
    /travel add はgeocoding APIによる正規化後の名前（例: 「Osaka」→「大阪市」）で保存するため、
    ユーザーが追加時と同じ入力をそのまま渡しても一致しないことがある。
    完全一致がなければ、入力をgeocodingで正規化した名前でも再検索する。
    """
    names = {loc["name"] for loc in locations}
    if place_name in names:
        return place_name

    try:
        geo = geocode_place(place_name)
    except GeocodingError:
        return None

    return geo.name if geo.name in names else None


def _cmd_travel_list() -> str:
    try:
        locations = load_temporary_locations(GCS_BUCKET_NAME)
    except StorageError as e:
        return f"一時地点データの読み込みに失敗しました: {e}"

    if not locations:
        return "現在登録されている一時地点はありません。"

    lines = ["現在登録されている一時地点:"]
    for loc in locations:
        lines.append(f"📍 {loc['name']}: {loc['start_date']} 〜 {loc['end_date']}")
    return "\n".join(lines)
