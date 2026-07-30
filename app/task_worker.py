"""
Cloud Tasksからのコマンド処理リクエストを受け取るワーカー（Service B: IAM認証必須・Cloud Tasksからのみ許可）。
実際のgeocoding・天気取得・GCS読み書きはここで行い、結果をDiscordの元メッセージにフォローアップする。
"""
from __future__ import annotations

import logging

from flask import Flask, request

import commands
from discord_client import DiscordAPIError, edit_original_response

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("task_worker")

app = Flask(__name__)


@app.route("/process", methods=["POST"])
def process():
    payload = request.get_json()
    application_id = payload["application_id"]
    interaction_token = payload["interaction_token"]
    command = payload["command"]
    subcommand = payload.get("subcommand")
    options = payload.get("options", {})

    try:
        content = commands.dispatch(command, subcommand, options)
    except Exception as e:
        # どんな例外でも、Discordへの無応答だけは避ける
        logger.error("コマンド処理中にエラーが発生しました: %s", e)
        content = "処理中にエラーが発生しました。"

    try:
        edit_original_response(application_id, interaction_token, content)
    except DiscordAPIError as e:
        logger.error("Discordへのフォローアップ送信に失敗しました: %s", e)
        return "discord notification failed", 500

    return "", 204
