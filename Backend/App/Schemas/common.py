"""Shared response DTOs."""
from pydantic import BaseModel


class MessageResponse(BaseModel):
    message: str
