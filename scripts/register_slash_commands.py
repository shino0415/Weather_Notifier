"""
Discordスラッシュコマンド（/weather, /travel）をギルド（特定サーバー）スコープで登録するスクリプト。
ローカルから一度だけ実行する。Cloud Run側にはデプロイしない。

必要な環境変数:
  DISCORD_BOT_TOKEN       Discord Developer PortalのBotタブで発行したトークン
  DISCORD_APPLICATION_ID  Application ID
  DISCORD_GUILD_ID        コマンドを登録する対象サーバーのID

実行方法:
  DISCORD_BOT_TOKEN=... DISCORD_APPLICATION_ID=... DISCORD_GUILD_ID=... \
    python scripts/register_slash_commands.py
"""
from __future__ import annotations

import os
import sys

import requests

DISCORD_API_BASE = "https://discord.com/api/v10"

STRING = 3
SUB_COMMAND = 1

COMMANDS = [
    {
        "name": "weather",
        "description": "今日の天気を今すぐ確認する",
        "options": [],
    },
    {
        "name": "help",
        "description": "利用できるコマンド一覧を表示する",
        "options": [],
    },
    {
        "name": "travel",
        "description": "一時地点（旅行先など）を管理する",
        "options": [
            {
                "name": "add",
                "description": "一時地点を追加する",
                "type": SUB_COMMAND,
                "options": [
                    {"name": "place_name", "description": "地名（例: 大阪）", "type": STRING, "required": True},
                    {"name": "start_date", "description": "開始日 (YYYY-MM-DD)", "type": STRING, "required": True},
                    {"name": "end_date", "description": "終了日 (YYYY-MM-DD)", "type": STRING, "required": True},
                ],
            },
            {
                "name": "remove",
                "description": "一時地点を削除する",
                "type": SUB_COMMAND,
                "options": [
                    {"name": "place_name", "description": "削除する地点名", "type": STRING, "required": True},
                ],
            },
            {
                "name": "list",
                "description": "登録されている一時地点の一覧を表示する",
                "type": SUB_COMMAND,
                "options": [],
            },
        ],
    },
]


def main() -> None:
    bot_token = os.environ["DISCORD_BOT_TOKEN"]
    application_id = os.environ["DISCORD_APPLICATION_ID"]
    guild_id = os.environ["DISCORD_GUILD_ID"]

    url = f"{DISCORD_API_BASE}/applications/{application_id}/guilds/{guild_id}/commands"
    headers = {"Authorization": f"Bot {bot_token}"}

    resp = requests.put(url, headers=headers, json=COMMANDS, timeout=10)
    resp.raise_for_status()

    print(f"{len(resp.json())}件のコマンドを登録しました。")


if __name__ == "__main__":
    try:
        main()
    except KeyError as e:
        print(f"環境変数 {e} が設定されていません。", file=sys.stderr)
        sys.exit(1)
    except requests.RequestException as e:
        print(f"コマンド登録に失敗しました: {e}", file=sys.stderr)
        sys.exit(1)
