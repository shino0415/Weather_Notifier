"""
Discord Interactions エンドポイント（Service A: 公開・認証なし）。
署名検証・本人IDチェックのみをここで行い、実処理はCloud Tasks経由でtask_worker（Service B）に委譲する。
"""
from __future__ import annotations

import logging
import os
from typing import Optional, Tuple

from flask import Flask, jsonify, request

from discord_verify import verify_request
from tasks_client import TaskEnqueueError, enqueue_command

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("interactions_server")

app = Flask(__name__)

DISCORD_PUBLIC_KEY = os.environ.get("DISCORD_PUBLIC_KEY")
DISCORD_APPLICATION_ID = os.environ.get("DISCORD_APPLICATION_ID")
DISCORD_OWNER_ID = os.environ.get("DISCORD_OWNER_ID")

PING = 1
APPLICATION_COMMAND = 2
PONG = 1
CHANNEL_MESSAGE_WITH_SOURCE = 4
DEFERRED_CHANNEL_MESSAGE_WITH_SOURCE = 5
SUB_COMMAND = 1
EPHEMERAL_FLAG = 64


@app.route("/interactions", methods=["POST"])
def interactions():
    signature = request.headers.get("X-Signature-Ed25519", "")
    timestamp = request.headers.get("X-Signature-Timestamp", "")
    body = request.get_data(cache=True)

    if not verify_request(signature, timestamp, body, DISCORD_PUBLIC_KEY):
        return "invalid request signature", 401

    interaction = request.get_json()

    if interaction["type"] == PING:
        return jsonify({"type": PONG})

    if interaction["type"] != APPLICATION_COMMAND:
        return jsonify({"type": PONG})

    user_id = _extract_user_id(interaction)
    if user_id != DISCORD_OWNER_ID:
        return jsonify(
            {
                "type": CHANNEL_MESSAGE_WITH_SOURCE,
                "data": {"content": "このコマンドを実行する権限がありません。", "flags": EPHEMERAL_FLAG},
            }
        )

    command, subcommand, options = _parse_command(interaction["data"])

    try:
        enqueue_command(
            application_id=DISCORD_APPLICATION_ID,
            interaction_token=interaction["token"],
            command=command,
            subcommand=subcommand,
            options=options,
        )
    except TaskEnqueueError as e:
        logger.error("タスク投入に失敗しました: %s", e)
        return jsonify(
            {
                "type": CHANNEL_MESSAGE_WITH_SOURCE,
                "data": {"content": "コマンドの受付に失敗しました。しばらくして再度お試しください。"},
            }
        )

    return jsonify({"type": DEFERRED_CHANNEL_MESSAGE_WITH_SOURCE})


def _extract_user_id(interaction: dict) -> Optional[str]:
    member = interaction.get("member")
    if member:
        return member.get("user", {}).get("id")
    user = interaction.get("user")
    if user:
        return user.get("id")
    return None


def _parse_command(data: dict) -> Tuple[str, Optional[str], dict]:
    """
    interaction.data からコマンド名・サブコマンド名・オプションを取り出す。
    /travel add のようなサブコマンドは options[0] にネストされて入ってくる。
    """
    command = data["name"]
    options = data.get("options", [])

    if options and options[0].get("type") == SUB_COMMAND:
        subcommand = options[0]["name"]
        sub_options = options[0].get("options", [])
        return command, subcommand, {opt["name"]: opt["value"] for opt in sub_options}

    return command, None, {opt["name"]: opt["value"] for opt in options}
