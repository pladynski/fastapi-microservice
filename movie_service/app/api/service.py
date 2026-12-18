import os

from hypertube.utils.exception.HypertubeException import HypertubeException
from graft_pypi_cast_service import GraftConfig
from graft_pypi_cast_service.casts import CastService

CAST_SERVICE_HOST_URL = 'ws://localhost:8002/ws'


def is_cast_present(cast_id: int):
    GraftConfig.host = os.environ.get('CAST_SERVICE_HOST_URL') or CAST_SERVICE_HOST_URL
    GraftConfig.stateless = True
    try:
        CastService.get_cast(cast_id)
        return True
    except HypertubeException:
        return False
