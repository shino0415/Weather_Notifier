"""
Discord Webhook 経由で通知を送るモジュール。
"""
from __future__ import annotations

import logging
import time
from typing import List

import requests

from weather_client import WeatherReport

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5  # 指数バックオフの基準秒数


class NotifyError(Exception):
    """通知送信に失敗した場合の例外"""


def format_message(reports: List[WeatherReport]) -> str:
    """複数地点の天気レポートを1つのDiscordメッセージにまとめる"""
    lines = ["おはようございます！本日の天気予報です ☀️🌧️"]

    for report in reports:
        lines.append("")
        lines.append(f"**📍 {report.location_name}**")
        lines.append(f"天気: {report.weather_text} / 最高 {report.temp_max}℃ / 最低 {report.temp_min}℃")

        # 時間帯別の降水確率は代表的な時間帯だけ抜粋（6,9,12,15,18,21時）
        target_hours = {6, 9, 12, 15, 18, 21}
        hourly_texts = []
        for h in report.hourly:
            hour = int(h.time.split("T")[1].split(":")[0])
            if hour in target_hours:
                hourly_texts.append(f"{hour}時:{h.precipitation_prob}%")
        if hourly_texts:
            lines.append("降水確率: " + " / ".join(hourly_texts))

    return "\n".join(lines)


def send_discord_notification(webhook_url: str, message: str) -> None:
    """
    Discord Webhookへメッセージを送信する。
    一時的な失敗（ネットワークエラー等）に備えて指数バックオフでリトライする。

    Raises:
        NotifyError: 最大リトライ回数を超えても送信に失敗した場合
    """
    payload = {"content": message}
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(webhook_url, json=payload, timeout=10)
            resp.raise_for_status()
            logger.info("Discordへの通知に成功しました (attempt %d)", attempt)
            return
        except requests.RequestException as e:
            last_error = e
            wait = RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1))
            logger.warning(
                "Discord通知に失敗しました (attempt %d/%d): %s. %d秒後にリトライします。",
                attempt, MAX_RETRIES, e, wait,
            )
            if attempt < MAX_RETRIES:
                time.sleep(wait)

    raise NotifyError(f"最大リトライ回数({MAX_RETRIES})を超えても通知に失敗しました: {last_error}")
