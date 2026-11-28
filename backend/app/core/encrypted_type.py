"""TypeDecorators that encrypt values transparently at the database layer (Fernet).

EncryptedString/EncryptedText/EncryptedJSON store ciphertext but return plain values through the ORM.
Encrypted columns cannot be searched/sorted in SQL: filter in Python or use a blind index.
Reads tolerate legacy plaintext rows (not yet backfilled) so a rolling migration never breaks reads.
"""
import json

from sqlalchemy import String, Text
from sqlalchemy.types import TypeDecorator

from app.core.security import decrypt_data, encrypt_data

FERNET_PREFIX = "gAAAA"  # every Fernet token starts with version byte 0x80 + timestamp -> this base64 prefix


def is_encrypted(value) -> bool:
    return isinstance(value, str) and value.startswith(FERNET_PREFIX)


class EncryptedString(TypeDecorator):
    """A SQLAlchemy TypeDecorator that encrypts/decrypts string values transparently.

    Values are stored encrypted in the database but returned as plain text
    when accessed through the ORM.
    """
    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Encrypt value before saving to the database."""
        if value is not None:
            return encrypt_data(value)
        return value

    def process_result_value(self, value, dialect):
        """Decrypt value when loading from the database."""
        if value is not None:
            return decrypt_data(value)
        return value


class EncryptedText(TypeDecorator):
    """Encrypted TEXT for clinical free text (ciphertext is ~1.4x longer, so never a bounded VARCHAR)."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt_data(value) if value else value  # '' / None stored as-is (nothing to protect)

    def process_result_value(self, value, dialect):
        if value and is_encrypted(value):
            return decrypt_data(value)
        return value  # legacy plaintext awaiting backfill


class EncryptedJSON(TypeDecorator):
    """A JSON-serialisable value stored as encrypted TEXT."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_data(json.dumps(value))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        raw = decrypt_data(value) if is_encrypted(value) else value
        return json.loads(raw) if isinstance(raw, str) else raw
