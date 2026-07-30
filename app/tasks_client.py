"""
Cloud Tasksへコマンド処理タスクを投入するモジュール。
Discordの3秒応答タイムアウト対策として、実処理はtask_worker（Service B）に非同期で委譲する。
"""
from __future__ import annotations

import json
import logging
import os

from google.cloud import tasks_v2

logger = logging.getLogger(__name__)

GCP_PROJECT = os.environ.get("GCP_PROJECT")
CLOUD_TASKS_LOCATION = os.environ.get("CLOUD_TASKS_LOCATION", "asia-northeast1")
CLOUD_TASKS_QUEUE = os.environ.get("CLOUD_TASKS_QUEUE", "weather-interactions-queue")
WORKER_URL = os.environ.get("WORKER_URL")  # 例: https://weather-interactions-worker-xxxx.a.run.app
CLOUD_TASKS_INVOKER_SA = os.environ.get("CLOUD_TASKS_INVOKER_SA")


class TaskEnqueueError(Exception):
    """Cloud Tasksへのタスク投入に失敗した場合の例外"""


def enqueue_command(
    application_id: str,
    interaction_token: str,
    command: str,
    subcommand: str | None,
    options: dict,
) -> None:
    """
    コマンド処理タスクをCloud Tasksに投入する。task_workerの/processへPOSTされる。

    Raises:
        TaskEnqueueError: タスク投入に失敗した場合
    """
    client = tasks_v2.CloudTasksClient()
    parent = client.queue_path(GCP_PROJECT, CLOUD_TASKS_LOCATION, CLOUD_TASKS_QUEUE)

    payload = {
        "application_id": application_id,
        "interaction_token": interaction_token,
        "command": command,
        "subcommand": subcommand,
        "options": options,
    }

    task = {
        "http_request": {
            "http_method": tasks_v2.HttpMethod.POST,
            "url": f"{WORKER_URL}/process",
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload).encode(),
            "oidc_token": {
                "service_account_email": CLOUD_TASKS_INVOKER_SA,
                "audience": WORKER_URL,
            },
        }
    }

    try:
        client.create_task(request={"parent": parent, "task": task})
    except Exception as e:
        logger.error("Cloud Tasksへのタスク投入に失敗しました: %s", e)
        raise TaskEnqueueError(f"タスク投入失敗: {e}") from e
