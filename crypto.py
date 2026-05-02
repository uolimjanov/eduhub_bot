import os
import hashlib
import hmac
import base64
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Random import get_random_bytes
from config import ENCRYPTION_KEY


def _derive_key(key_str: str, salt: bytes) -> bytes:
    return PBKDF2(key_str, salt, dkLen=32, count=100_000)


def encrypt(plaintext: str) -> str:
    salt = get_random_bytes(16)
    nonce = get_random_bytes(12)
    key = _derive_key(ENCRYPTION_KEY, salt)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ct, tag = cipher.encrypt_and_digest(plaintext.encode())
    raw = salt + nonce + tag + ct
    mac = hmac.new(ENCRYPTION_KEY.encode(), raw, hashlib.sha256).digest()
    return base64.b64encode(mac + raw).decode()


def decrypt(cipher_b64: str) -> str:
    raw = base64.b64decode(cipher_b64)
    mac_stored, payload = raw[:32], raw[32:]
    mac_calc = hmac.new(ENCRYPTION_KEY.encode(), payload, hashlib.sha256).digest()
    if not hmac.compare_digest(mac_stored, mac_calc):
        raise ValueError("HMAC verification failed")
    salt, nonce, tag, ct = payload[:16], payload[16:28], payload[28:44], payload[44:]
    key = _derive_key(ENCRYPTION_KEY, salt)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ct, tag).decode()


def hash_field(value: str) -> str:
    return hashlib.sha256((ENCRYPTION_KEY + value).encode()).hexdigest()
