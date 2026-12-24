from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config, users

bearer = HTTPBearer(auto_error=False)


def create_token(username: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": username, "exp": expires}, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> users.User:
    unauthorized = HTTPException(401, "인증이 필요합니다.", {"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(
            credentials.credentials,
            config.JWT_SECRET,
            algorithms=[config.JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized
    # 권한은 토큰이 아니라 DB의 현재 값을 사용한다.
    user = users.get_user(claims["sub"])
    if user is None:
        raise unauthorized
    return user
