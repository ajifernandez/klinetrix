import re
from uuid import uuid4

from fastapi import Request


_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def request_id_for(request: Request) -> str:
    candidate = getattr(request.state, "request_id", None) or request.headers.get(
        "X-Request-ID", ""
    )
    candidate = str(candidate).strip()
    if _REQUEST_ID_PATTERN.fullmatch(candidate):
        return candidate
    return str(uuid4())