"""
天気通知Botのエントリーポイント。

通常運用: コンテナ常駐し、config.yaml の notify.hour/minute に毎日1回通知を送る。
デバッグ用: `RUN_ONCE=true` 環境変数を立てると、起動直後に1回だけ実行して終了する。
"""
from __future__ import annotations

import logging
import os
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from config_loader import load_config
from notifier import NotifyError, send_discord_notification
from weather_service import CONFIG_PATH, build_weather_message, resolve_today_locations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")


def run_job() -> None:
    """今日の対象地点すべての天気を取得し、まとめて1通のDiscord通知を送る"""
    logger.info("天気通知ジョブを開始します")

    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        logger.error("環境変数 DISCORD_WEBHOOK_URL が設定されていません。処理を中断します。")
        return

    try:
        config = load_config(CONFIG_PATH)
    except Exception as e:
        logger.error("config.yaml の読み込みに失敗しました: %s", e)
        return

    locations = resolve_today_locations(config)
    logger.info("本日の通知対象地点: %s", [loc.name for loc in locations])

    message = build_weather_message(locations)
    if message is None:
        logger.error("すべての地点で天気取得に失敗したため、通知を送信しません。")
        return

    try:
        send_discord_notification(webhook_url, message)
    except NotifyError as e:
        logger.error("通知の送信に失敗しました: %s", e)

    logger.info("天気通知ジョブが完了しました")


def main() -> None:
    if os.environ.get("RUN_ONCE", "false").lower() == "true":
        logger.info("RUN_ONCE=true のため、即時実行モードで起動します")
        run_job()
        sys.exit(0)

    try:
        config = load_config(CONFIG_PATH)
    except Exception as e:
        logger.error("起動時の config.yaml 読み込みに失敗しました: %s", e)
        sys.exit(1)

    hour = config.get("notify", {}).get("hour", 7)
    minute = config.get("notify", {}).get("minute", 0)

    scheduler = BlockingScheduler(timezone="Asia/Tokyo")
    scheduler.add_job(run_job, "cron", hour=hour, minute=minute, id="daily_weather_notify")
    logger.info("スケジューラを起動しました。毎日 %02d:%02d に通知します。", hour, minute)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("スケジューラを終了します")


if __name__ == "__main__":
    main()
