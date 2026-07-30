"""
Discord Interactionsリクエストの署名検証モジュール。
公式ドキュメント: https://discord.com/developers/docs/interactions/receiving-and-responding#security-and-authorization
"""
from __future__ import annotations

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey


def verify_request(signature: str, timestamp: str, body: bytes, public_key_hex: str) -> bool:
    """
    Ed25519署名を検証する。
    body はJSONパース前の生のリクエストボディでなければならない。
    """
    try:
        verify_key = VerifyKey(bytes.fromhex(public_key_hex))
        verify_key.verify(timestamp.encode() + body, bytes.fromhex(signature))
        return True
    except (BadSignatureError, ValueError, TypeError):
        return False
