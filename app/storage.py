"""
Cloud Storage上のJSONファイルで一時地点データを読み書きするモジュール。
単一オーナー・低頻度更新という前提のもと、排他制御は行わず全件上書きする。
"""
from __future__ import annotations

import json
import logging
from typing import List

from google.cloud import storage
from google.cloud.exceptions import NotFound

logger = logging.getLogger(__name__)

DEFAULT_OBJECT_PATH = "temporary_locations.json"


class StorageError(Exception):
    """一時地点データのGCS読み書きに失敗した場合の例外"""


def load_temporary_locations(bucket_name: str, object_path: str = DEFAULT_OBJECT_PATH) -> List[dict]:
    """
    GCSから一時地点のリストを読み込む。
    オブジェクトが存在しない場合（初回起動時など）は空リストを返す。
    """
    try:
        client = storage.Client()
        blob = client.bucket(bucket_name).blob(object_path)
        data = json.loads(blob.download_as_text())
        return data.get("locations", [])
    except NotFound:
        return []
    except (json.JSONDecodeError, OSError) as e:
        raise StorageError(f"一時地点データの読み込みに失敗しました: {e}") from e
    except Exception as e:
        raise StorageError(f"GCSアクセスに失敗しました: {e}") from e


def save_temporary_locations(
    bucket_name: str, locations: List[dict], object_path: str = DEFAULT_OBJECT_PATH
) -> None:
    """一時地点のリストをGCSへ全件上書きで保存する。"""
    try:
        client = storage.Client()
        blob = client.bucket(bucket_name).blob(object_path)
        blob.upload_from_string(
            json.dumps({"locations": locations}, ensure_ascii=False, indent=2),
            content_type="application/json",
        )
    except Exception as e:
        raise StorageError(f"GCSへの書き込みに失敗しました: {e}") from e
