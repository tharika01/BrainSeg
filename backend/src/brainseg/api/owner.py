"""Who is asking. Without login yet, everyone is one built-in local user."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends

LOCAL_USER = UUID("00000000-0000-4000-8000-000000000001")


def current_owner() -> UUID:
    """Identify the person. Only this changes when login arrives."""
    return LOCAL_USER


Owner = Annotated[UUID, Depends(current_owner)]
