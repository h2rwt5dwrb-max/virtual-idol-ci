from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import ConnectionDep
from app.services import auth

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    connection: ConnectionDep, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return auth.current_user(connection, credentials.credentials)


CurrentUser = Annotated[dict, Depends(get_current_user)]


def require_manager(user: CurrentUser):
    if user["role"] != "manager":
        raise HTTPException(status_code=403, detail="매니저 권한이 필요합니다.")
