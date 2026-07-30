"""
Discord Interactionsのフォローアップ（deferred応答の後追い編集）を送るモジュール。
notifier.py のWebhook通知とは異なり、interaction tokenを使って元メッセージをPATCHする。
公式ドキュメント: https://discord.com/developers/docs/interactions/receiving-and-responding
"""
from __future__ import annotations

import logging

import requests

logger = logging.getLogger(__name__)

DISCORD_API_BASE = "https://discord.com/api/v10"


class DiscordAPIError(Exception):
    """Discordフォローアップ送信に失敗した場合の例外"""


def edit_original_response(application_id: str, interaction_token: str, content: str) -> None:
    """
    deferされたinteractionの元メッセージを、実際の結果内容で書き換える。

    Raises:
        DiscordAPIError: 送信に失敗した場合
    """
    url = f"{DISCORD_API_BASE}/webhooks/{application_id}/{interaction_token}/messages/@original"

    try:
        resp = requests.patch(url, json={"content": content}, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.error("Discordフォローアップの送信に失敗しました: %s", e)
        raise DiscordAPIError(f"フォローアップ送信失敗: {e}") from e
