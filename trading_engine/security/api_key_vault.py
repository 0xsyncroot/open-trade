"""
API Key Vault - Python version of the encrypted key manager.

Decrypts exchange API keys that were encrypted by the Node.js vault
(AES-256-GCM with PBKDF2-derived keys). This allows the Python trading
engine to securely load API credentials at runtime.

Encryption parameters are identical to security/vault/key-manager.ts:
  - Algorithm: AES-256-GCM
  - IV: 16 bytes
  - Key derivation: PBKDF2-HMAC-SHA512, 100,000 iterations, 32-byte key
  - Payload format: JSON with iv, ciphertext, authTag (all hex), version

Dependencies: cryptography (or stdlib hashlib + Crypto)
"""

import hashlib
import json
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# ---------------------------------------------------------------------------
# Constants (must match Node.js key-manager.ts)
# ---------------------------------------------------------------------------

PBKDF2_ITERATIONS = 100_000
KEY_LENGTH = 32  # bytes (256 bits)
IV_LENGTH = 16  # bytes


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class EncryptedPayload:
    """Mirrors the TypeScript EncryptedPayload interface."""

    iv: str  # hex
    ciphertext: str  # hex
    auth_tag: str  # hex (called authTag in JSON)
    version: int = 1

    def to_dict(self) -> dict:
        return {
            "iv": self.iv,
            "ciphertext": self.ciphertext,
            "authTag": self.auth_tag,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EncryptedPayload":
        return cls(
            iv=data["iv"],
            ciphertext=data["ciphertext"],
            auth_tag=data["authTag"],
            version=data.get("version", 1),
        )


@dataclass
class ExchangeApiKey:
    """Decrypted exchange API key bundle."""

    exchange_id: str
    api_key: str
    api_secret: str
    passphrase: Optional[str] = None
    permissions: list[str] = field(default_factory=list)
    created_at: str = ""
    expires_at: Optional[str] = None

    def is_expired(self) -> bool:
        if not self.expires_at:
            return False
        try:
            exp = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            return exp < datetime.now(timezone.utc)
        except ValueError:
            return False

    def has_permission(self, perm: str) -> bool:
        return perm in self.permissions


# ---------------------------------------------------------------------------
# Key derivation
# ---------------------------------------------------------------------------


def _derive_key(master_key: str, salt: str) -> bytes:
    """Derive a 256-bit encryption key using PBKDF2-HMAC-SHA512."""
    return hashlib.pbkdf2_hmac(
        "sha512",
        master_key.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
        dklen=KEY_LENGTH,
    )


# ---------------------------------------------------------------------------
# Encrypt / Decrypt
# ---------------------------------------------------------------------------


def encrypt(plaintext: str, master_key: str, salt: str) -> EncryptedPayload:
    """
    Encrypt plaintext using AES-256-GCM.
    Produces output compatible with the Node.js key-manager.
    """
    key = _derive_key(master_key, salt)
    iv = secrets.token_bytes(IV_LENGTH)
    aesgcm = AESGCM(key)

    # AESGCM.encrypt appends the 16-byte auth tag to the ciphertext
    ct_with_tag = aesgcm.encrypt(iv, plaintext.encode("utf-8"), None)
    ciphertext = ct_with_tag[:-16]
    auth_tag = ct_with_tag[-16:]

    return EncryptedPayload(
        iv=iv.hex(),
        ciphertext=ciphertext.hex(),
        auth_tag=auth_tag.hex(),
    )


def decrypt(payload: EncryptedPayload, master_key: str, salt: str) -> str:
    """
    Decrypt an AES-256-GCM encrypted payload.
    Compatible with payloads created by the Node.js key-manager.
    """
    key = _derive_key(master_key, salt)
    iv = bytes.fromhex(payload.iv)
    ciphertext = bytes.fromhex(payload.ciphertext)
    auth_tag = bytes.fromhex(payload.auth_tag)

    aesgcm = AESGCM(key)
    # Re-combine ciphertext + auth tag as AESGCM.decrypt expects
    plaintext = aesgcm.decrypt(iv, ciphertext + auth_tag, None)
    return plaintext.decode("utf-8")


# ---------------------------------------------------------------------------
# KeyVault class
# ---------------------------------------------------------------------------


class KeyVault:
    """
    Manages encrypted exchange API keys.

    Usage:
        vault = KeyVault.from_env()
        encrypted = vault.encrypt_api_key(api_key_data)
        decrypted = vault.decrypt_api_key(encrypted)
    """

    def __init__(self, master_key: str, salt: str):
        if not master_key or len(master_key) < 32:
            raise ValueError(
                "VAULT_MASTER_KEY must be at least 32 characters. "
                "Generate with: openssl rand -hex 32"
            )
        if not salt or len(salt) < 16:
            raise ValueError(
                "VAULT_KEY_DERIVATION_SALT must be at least 16 characters."
            )
        self._master_key = master_key
        self._salt = salt

    @classmethod
    def from_env(cls) -> "KeyVault":
        """Create a KeyVault using environment variables."""
        return cls(
            master_key=os.environ.get("VAULT_MASTER_KEY", ""),
            salt=os.environ.get("VAULT_KEY_DERIVATION_SALT", ""),
        )

    def encrypt_api_key(self, api_key: ExchangeApiKey) -> EncryptedPayload:
        """Encrypt an API key bundle for storage."""
        data = {
            "exchangeId": api_key.exchange_id,
            "apiKey": api_key.api_key,
            "apiSecret": api_key.api_secret,
            "passphrase": api_key.passphrase,
            "permissions": api_key.permissions,
            "createdAt": api_key.created_at,
            "expiresAt": api_key.expires_at,
        }
        return encrypt(json.dumps(data), self._master_key, self._salt)

    def decrypt_api_key(self, payload: EncryptedPayload) -> ExchangeApiKey:
        """Decrypt a stored API key bundle."""
        plaintext = decrypt(payload, self._master_key, self._salt)
        data = json.loads(plaintext)
        return ExchangeApiKey(
            exchange_id=data["exchangeId"],
            api_key=data["apiKey"],
            api_secret=data["apiSecret"],
            passphrase=data.get("passphrase"),
            permissions=data.get("permissions", []),
            created_at=data.get("createdAt", ""),
            expires_at=data.get("expiresAt"),
        )

    def decrypt_from_file(self, filepath: str) -> ExchangeApiKey:
        """Load and decrypt an API key from a JSON file."""
        with open(filepath, "r") as f:
            data = json.load(f)
        payload = EncryptedPayload.from_dict(data)
        return self.decrypt_api_key(payload)

    def validate_api_key(
        self, api_key: ExchangeApiKey, required_permissions: list[str]
    ) -> tuple[bool, Optional[str]]:
        """
        Validate that an API key is not expired and has required permissions.

        Returns:
            (is_valid, reason) - reason is None if valid.
        """
        if api_key.is_expired():
            return False, "API key has expired"

        missing = [p for p in required_permissions if not api_key.has_permission(p)]
        if missing:
            return False, f"Missing permissions: {', '.join(missing)}"

        return True, None
