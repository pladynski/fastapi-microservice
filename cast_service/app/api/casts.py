import asyncio
import threading
from dataclasses import dataclass
from typing import Optional

from app.api.models import CastIn
from app.api import db_manager
from app.api.db import database, metadata, engine


@dataclass
class CastDto:
    id: int = 0
    name: str = ""
    nationality: Optional[str] = None


_loop = asyncio.new_event_loop()
_lock = threading.Lock()
_db_ready = False


def _run(coro):
    global _db_ready
    with _lock:
        if not _db_ready:
            metadata.create_all(engine)
            _loop.run_until_complete(database.connect())
            _db_ready = True
        return _loop.run_until_complete(coro)


class CastService:
    @staticmethod
    def create_cast(name: str, nationality: Optional[str] = None) -> CastDto:
        cast_id = _run(db_manager.add_cast(CastIn(name=name, nationality=nationality)))
        return CastDto(id=cast_id, name=name, nationality=nationality)

    @staticmethod
    def get_cast(id: int) -> CastDto:
        cast = _run(db_manager.get_cast(id))
        if not cast:
            raise LookupError("Cast not found")
        return CastDto(id=cast['id'], name=cast['name'], nationality=cast['nationality'])
