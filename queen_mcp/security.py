from __future__ import annotations

import secrets


def create_session_token() -> str:
    """Return a fresh 256-bit bearer token for one running session."""
    return secrets.token_urlsafe(32)
