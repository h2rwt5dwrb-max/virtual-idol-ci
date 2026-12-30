from fastapi import APIRouter
from pydantic import BaseModel

from app.core.database import ConnectionDep
from app.services import idols

router = APIRouter(prefix="/idols", tags=["아이돌"])


class IdolSummary(BaseModel):
    idol_number: int
    name: str
    image_url: str


class IdolProfile(IdolSummary):
    age: int
    personality: str
    speaking_style: str
    world: str
    look: str
    likes: list[str]
    catchphrase: str


@router.get("")
def read_idols(connection: ConnectionDep) -> list[IdolSummary]:
    return idols.list_idols(connection)


@router.get("/{idol_number}", responses={404: {"description": "아이돌을 찾을 수 없습니다."}})
def read_idol(idol_number: int, connection: ConnectionDep) -> IdolProfile:
    return idols.get_idol(connection, idol_number)
