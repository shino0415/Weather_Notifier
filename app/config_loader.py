"""
config.yaml を読み込み、当日通知すべき地点一覧を返すモジュール。
固定地点は常に含まれ、一時地点は start_date <= 今日 <= end_date の場合のみ含まれる。
"""
from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass
from typing import List, Optional
from zoneinfo import ZoneInfo

import yaml

logger = logging.getLogger(__name__)

JST = ZoneInfo("Asia/Tokyo")


@dataclass
class Location:
    name: str
    lat: float
    lon: float


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_today_locations(
    default_location: dict,
    temporary_locations: Optional[List[dict]],
    today: datetime.date | None = None,
) -> List[Location]:
    """
    default_location・temporary_locations（辞書のリスト）から、
    今日通知すべき地点のリストを返す。固定地点は必ず先頭に含まれる。
    """
    if today is None:
        # コンテナのタイムゾーン設定に依存しないよう、明示的にJSTの日付を使う
        # （Service A/BのDockerfile.webはTZ=Asia/Tokyoを設定していないため）
        today = datetime.datetime.now(JST).date()

    locations: List[Location] = []

    locations.append(
        Location(name=default_location["name"], lat=default_location["lat"], lon=default_location["lon"])
    )

    for temp in temporary_locations or []:
        try:
            start = datetime.date.fromisoformat(temp["start_date"])
            end = datetime.date.fromisoformat(temp["end_date"])
        except (KeyError, ValueError) as e:
            logger.warning("temporary_locations の日付形式が不正なためスキップします: %s (%s)", temp, e)
            continue

        if start <= today <= end:
            locations.append(Location(name=temp["name"], lat=temp["lat"], lon=temp["lon"]))
            logger.info("期間限定地点を追加: %s (%s〜%s)", temp["name"], start, end)

    return locations
