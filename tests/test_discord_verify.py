from nacl.signing import SigningKey

from discord_verify import verify_request


def _signed_request(body: bytes, timestamp: str = "1723600000"):
    signing_key = SigningKey.generate()
    public_key_hex = signing_key.verify_key.encode().hex()
    signature_hex = signing_key.sign(timestamp.encode() + body).signature.hex()
    return signature_hex, timestamp, public_key_hex


def test_verify_request_accepts_valid_signature():
    body = b'{"type": 1}'
    signature, timestamp, public_key = _signed_request(body)

    assert verify_request(signature, timestamp, body, public_key) is True


def test_verify_request_rejects_tampered_body():
    body = b'{"type": 1}'
    signature, timestamp, public_key = _signed_request(body)

    assert verify_request(signature, timestamp, b'{"type": 2}', public_key) is False


def test_verify_request_rejects_wrong_signing_key():
    body = b'{"type": 1}'
    signature, timestamp, _ = _signed_request(body)
    other_public_key = SigningKey.generate().verify_key.encode().hex()

    assert verify_request(signature, timestamp, body, other_public_key) is False


def test_verify_request_rejects_malformed_signature_hex():
    assert verify_request("not-hex", "1723600000", b"{}", "00" * 32) is False


def test_verify_request_rejects_malformed_public_key_hex():
    signature, timestamp, _ = _signed_request(b"{}")

    assert verify_request(signature, timestamp, b"{}", "not-hex") is False
