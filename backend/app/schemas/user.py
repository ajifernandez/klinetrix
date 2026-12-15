from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

SupportedLanguage = Literal["es", "en"]


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    is_medical_professional: bool = False
    role: Optional[str] = None
    license_number: Optional[str] = None
    specialty: Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    license_number: Optional[str] = None
    specialty: Optional[str] = None


class UserPreferencesUpdate(BaseModel):
    preferred_language: SupportedLanguage


class UserPreferences(BaseModel):
    preferred_language: SupportedLanguage


class User(UserBase):
    id: int
    clinic_id: Optional[int] = None
    membership_id: Optional[int] = None
    commission_pct: Optional[float] = None
    is_active: bool
    is_superuser: bool
    is_first_login: bool
    preferred_language: SupportedLanguage = "es"
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class ClinicBrief(BaseModel):
    id: int
    name: str
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    status: Optional[str] = None
    plan_name: Optional[str] = None
    access_mode: Optional[str] = None
    read_only_until: Optional[datetime] = None
    clinic_type: str = "general_medicine"
    clinic_specialties: list[str] = Field(default_factory=list)
    enabled_modules: list[str] = Field(default_factory=list)


class UserMe(User):
    """/auth/me: user + everything the frontend needs to build its menu."""
    permissions: list[str] = []
    addons: list[str] = []
    clinic: Optional[ClinicBrief] = None
    home: str = "/"
    billing: Optional[dict] = None
    memberships: list[dict] = Field(default_factory=list)
    support_access: bool = False


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserLoginResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str
    user: User
    requires_password_change: bool
    dashboard_url: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class PasswordReset(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8)


class TemporaryPasswordLogin(BaseModel):
    email: EmailStr
    temporary_password: str


class MedicalProfessionalRegister(BaseModel):
    email: EmailStr
    full_name: str
    license_number: Optional[str] = None
    specialty: Optional[str] = None
    role: str = "specialist"
    registration_token: Optional[str] = None  # reserved for private registration
