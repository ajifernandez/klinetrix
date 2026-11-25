"""Public build metadata endpoint."""
import os
import subprocess
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()


@lru_cache(maxsize=1)
def _git_metadata() -> dict[str, str]:
    """Resolve metadata from a source checkout when no build args were injected."""
    repo_root = Path(__file__).resolve().parents[3]
    if not (repo_root / ".git").exists():
        return {}

    def git(*args: str) -> str:
        try:
            result = subprocess.run(
                ["git", "-C", str(repo_root), *args],
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        return result.stdout.strip()

    commit = git("rev-parse", "--short=12", "HEAD")
    if not commit:
        return {}

    tag = git("describe", "--tags", "--exact-match", "HEAD")
    dirty = bool(git("status", "--porcelain"))
    version = tag if tag and not dirty else f"dev-{commit}{'-dirty' if dirty else ''}"
    return {"version": version, "commit": commit}


@router.get("/version")
@router.get("/version/", include_in_schema=False)
def get_version():
    """Return non-sensitive build metadata for support and deployment checks."""
    git_info = _git_metadata()
    commit = os.getenv("APP_COMMIT") or git_info.get("commit") or "unknown"
    version = os.getenv("APP_VERSION") or git_info.get("version")
    if not version:
        version = f"dev-{commit}" if commit != "unknown" else "unknown"

    return {
        "version": version,
        "commit": commit,
        "built_at": os.getenv("APP_BUILD_DATE") or None,
    }