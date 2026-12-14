from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String
from sqlalchemy.dialects.postgresql import JSONB

from app.core.encrypted_type import EncryptedString
from app.db.session import Base


class DemoRequest(Base):
    """A prospect asking for a demo from the public site. Contact data is PII, so it is encrypted at rest."""
    __tablename__ = "demo_requests"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(EncryptedString, nullable=False)
    clinic_name = Column(EncryptedString, nullable=True)
    email = Column(EncryptedString, nullable=False)
    phone = Column(EncryptedString, nullable=True)
    message = Column(EncryptedString, nullable=True)
    clinic_type = Column(String(32), nullable=False, default="general_medicine", server_default="general_medicine")
    clinic_specialties = Column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
        server_default="[]",
    )
    contact_consent = Column(Boolean, default=False, nullable=False)  # agreed to be contacted about the demo
    status = Column(String(20), default="new", nullable=False)  # new | contacted | closed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
