from app.core.config import Settings
from app.core.security import read_access_token


def get_signed_chat_user_id(settings: Settings, token: str) -> str:
    user_id, _ = read_access_token(token, settings)
    return str(user_id)
