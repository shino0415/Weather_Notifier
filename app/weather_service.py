"""
今日の通知対象地点の解決と、天気メッセージの組み立てを行う共通ロジック。
main.py（毎日のバッチ通知）と commands.py（/weatherコマンド）の両方から使われる。
"""
from __future__ import annotations

import logging
import os
from typing import List, Optional

from config_loader import Location, get_today_locations
from notifier import format_message
from storage import StorageError, load_temporary_locations
from weather_client import WeatherFetchError, fetch_weather

logger = logging.getLogger(__name__)

CONFIG_PATH = os.environ.get("CONFIG_PATH", "/app/config.yaml")
GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME")


def resolve_today_locations(config: dict) -> List[Location]:
    """
    今日の通知対象地点を解決する。
    一時地点はGCS_BUCKET_NAMEが設定されていればGCSから読み込み、
    未設定または読み込み失敗時はconfig.yamlのtemporary_locations（ローカル開発用フォールバック）を使う。
    """
    temporary_locations = config.get("temporary_locations", [])

    if GCS_BUCKET_NAME:
        try:
            temporary_locations = load_temporary_locations(GCS_BUCKET_NAME)
        except StorageError as e:
            logger.warning(
                "GCSからの一時地点読み込みに失敗したため、config.yamlの内容で継続します: %s", e
            )

    return get_today_locations(config["default_location"], temporary_locations)


def build_weather_message(locations: List[Location]) -> Optional[str]:
    """locationsの天気をまとめて取得し、Discordメッセージを組み立てる。全地点で失敗した場合はNone。"""
    reports = []
    for loc in locations:
        try:
            report = fetch_weather(loc.name, loc.lat, loc.lon)
            reports.append(report)
        except WeatherFetchError as e:
            # 1地点の取得失敗で全体を止めない。取得できた分だけ通知する。
            logger.error("%s の天気取得に失敗したためスキップします: %s", loc.name, e)

    if not reports:
        return None

    return format_message(reports)
