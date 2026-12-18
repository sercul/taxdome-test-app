import sys
import time
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_SECRET
from app.errors import ApiError

bearer = HTTPBearer(auto_error=False)


def make_token(firm_uuid: str, lifetime_seconds: int = 3600) -> str:
    claims = {"sub": firm_uuid, "exp": int(time.time()) + lifetime_seconds}
    return jwt.encode(claims, JWT_SECRET, algorithm="HS256")


def current_firm(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    """Return the UUID of the firm that the token belongs to."""
    try:
        # The algorithm is fixed here and never taken from the token.
        claims = jwt.decode(
            credentials.credentials if credentials else "",
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise ApiError(401, "unauthorized", "A valid bearer token is required.") from None
    return claims["sub"]


if __name__ == "__main__":
    print(make_token(sys.argv[1]))
