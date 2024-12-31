from typing import Union

from fastapi import FastAPI
from api.handler import opportunities

app = FastAPI()

app.include_router(opportunities, prefix='/api/v1/opportunities', tags=['opportunities'])
