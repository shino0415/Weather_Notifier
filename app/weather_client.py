"""
Open-Meteo API から天気情報を取得するモジュール。
APIキー登録不要・無料で利用できる。
公式ドキュメント: https://open-meteo.com/en/docs
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import requests

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo の weather_code を日本語の天気表現に簡易変換するテーブル
# 参考: https://open-meteo.com/en/docs (WMO Weather interpretation codes)
WEATHER_CODE_MAP = {
    0: "快晴",
    1: "晴れ", 2: "晴れ時々曇り", 3: "曇り",
    45: "霧", 48: "霧（霜）",
    51: "小雨（霧雨）", 53: "霧雨", 55: "強い霧雨",
    61: "小雨", 63: "雨", 65: "大雨",
    71: "小雪", 73: "雪", 75: "大雪",
    80: "にわか雨", 81: "にわか雨（やや強い）", 82: "激しいにわか雨",
    95: "雷雨", 96: "雷雨（雹を伴う）", 99: "雷雨（激しい雹を伴う）",
}


@dataclass
class HourlyForecast:
    time: str            # "2026-07-10T07:00"
    precipitation_prob: int  # %


@dataclass
class WeatherReport:
    location_name: str
    weather_text: str
    temp_max: float
    temp_min: float
    hourly: List[HourlyForecast]


class WeatherFetchError(Exception):
    """天気情報の取得に失敗した場合の例外"""


def fetch_weather(location_name: str, lat: float, lon: float) -> WeatherReport:
    """
    指定した緯度経度の当日の天気予報を取得する。

    Raises:
        WeatherFetchError: API呼び出しに失敗した場合
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "weathercode,temperature_2m_max,temperature_2m_min",
        "hourly": "precipitation_probability",
        "timezone": "Asia/Tokyo",
        "forecast_days": 1,
    }

    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.error("天気APIの呼び出しに失敗しました: %s", e)
        raise WeatherFetchError(f"API呼び出し失敗: {e}") from e
    except ValueError as e:
        logger.error("天気APIのレスポンスのJSON解析に失敗しました: %s", e)
        raise WeatherFetchError(f"JSON解析失敗: {e}") from e

    try:
        daily = data["daily"]
        weather_code = daily["weathercode"][0]
        temp_max = daily["temperature_2m_max"][0]
        temp_min = daily["temperature_2m_min"][0]

        hourly_times = data["hourly"]["time"]
        hourly_probs = data["hourly"]["precipitation_probability"]
        hourly = [
            HourlyForecast(time=t, precipitation_prob=p)
            for t, p in zip(hourly_times, hourly_probs)
        ]
    except (KeyError, IndexError) as e:
        logger.error("天気APIのレスポンス形式が想定外です: %s", e)
        raise WeatherFetchError(f"レスポンス形式異常: {e}") from e

    weather_text = WEATHER_CODE_MAP.get(weather_code, f"不明な天気コード({weather_code})")

    return WeatherReport(
        location_name=location_name,
        weather_text=weather_text,
        temp_max=temp_max,
        temp_min=temp_min,
        hourly=hourly,
    )
