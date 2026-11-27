import secrets


def new_room_name(consultation_id: int) -> str:
    """Jitsi rooms have no other access barrier, so the name is the secret: 128 random bits."""
    return f"Telemed_{consultation_id}_{secrets.token_hex(16)}"
