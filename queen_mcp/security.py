from __future__ import annotations

import secrets


def new_session_token() -> str:
    """Create a high-entropy bearer token for one server session."""
    return secrets.token_urlsafe(36)
