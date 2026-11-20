"""EncryptedString TypeDecorator for automatic PII encryption at the database layer."""
from sqlalchemy import String
from sqlalchemy.types import TypeDecorator

from app.core.security import decrypt_data, encrypt_data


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
