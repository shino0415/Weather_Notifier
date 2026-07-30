"""
Open-Meteo Geocoding API から地名を緯度経度に変換するモジュール。
APIキー登録不要・無料で利用できる。
公式ドキュメント: https://open-meteo.com/en/docs/geocoding-api
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import requests

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


@dataclass
class GeocodeResult:
    name: str
    lat: float
    lon: float
    country: str
    admin1: Optional[str]


class GeocodingError(Exception):
    """地名からの緯度経度解決に失敗した場合の例外"""


def geocode_place(place_name: str) -> GeocodeResult:
    """
    地名から緯度経度を解決する。

    Raises:
        GeocodingError: API呼び出しに失敗した場合、または該当地点が見つからなかった場合
    """
    params = {"name": place_name, "count": 1, "language": "ja", "format": "json"}

    try:
        resp = requests.get(GEOCODING_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise GeocodingError(f"Geocoding API呼び出し失敗: {e}") from e
    except ValueError as e:
        raise GeocodingError(f"Geocoding APIレスポンスのJSON解析に失敗しました: {e}") from e

    results = data.get("results")
    if not results:
        raise GeocodingError(f"地点が見つかりませんでした: {place_name}")

    top = results[0]
    try:
        return GeocodeResult(
            name=top["name"],
            lat=top["latitude"],
            lon=top["longitude"],
            country=top.get("country", ""),
            admin1=top.get("admin1"),
        )
    except KeyError as e:
        raise GeocodingError(f"Geocoding APIレスポンス形式が想定外です: {e}") from e
