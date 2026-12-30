from fastapi import APIRouter
from pydantic import BaseModel, field_validator

from app.core.auth import CurrentUser
from app.core.database import ConnectionDep
from app.services import auth

router = APIRouter(prefix="/auth", tags=["회원"])


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username", "password")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("빈 값은 허용되지 않습니다.")
        return value


class SignupRequest(LoginRequest):
    nickname: str

    @field_validator("nickname")
    @classmethod
    def nickname_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("빈 값은 허용되지 않습니다.")
        return value


class Member(BaseModel):
    user_id: int
    username: str
    nickname: str
    role: str


class Me(BaseModel):
    user_id: int
    nickname: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str


@router.post("/signup", status_code=201, responses={409: {"description": "이미 사용 중인 아이디"}})
def signup(data: SignupRequest, connection: ConnectionDep) -> Member:
    return auth.signup(connection, data.username, data.password, data.nickname)


@router.post("/login", responses={401: {"description": "아이디 또는 비밀번호가 틀림"}})
def login(data: LoginRequest, connection: ConnectionDep) -> Token:
    return auth.login(connection, data.username, data.password)


@router.get("/me", responses={401: {"description": "토큰이 없거나 유효하지 않음"}})
def me(user: CurrentUser) -> Me:
    return Me(**user)
