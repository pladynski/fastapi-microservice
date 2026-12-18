# Graftcode version

This fork replaces the REST call between `movie_service` and `cast_service` with [Graftcode](https://www.graftcode.com). The topology stays the same: `movie_service` (port 8001) and `cast_service` (port 8002) each run in their own process with their own PostgreSQL database, and `movie_service` checks that the casts of a movie exist by calling `cast_service` over the network. `cast_service` is now a plain Python module hosted by Graftcode Gateway (`gg`) instead of a FastAPI app served by uvicorn. `movie_service` calls it through a graft package that Graftcode generated from the Python code, instead of `httpx` + HTTP. The HTTP API of `movie_service` (`/api/v1/movies/...`) is unchanged.

## What changed (commit `93f5790`)

- `cast_service/app/api/casts.py` (producer): the FastAPI routes `POST /api/v1/casts/` and `GET /api/v1/casts/{id}/` are replaced in place by the class `CastService` with public static methods `create_cast(name, nationality)` and `get_cast(id)`. They return a `CastDto` dataclass (`id`, `name`, `nationality`) and use the unchanged `db_manager` / `databases` code. `get_cast` raises `LookupError("Cast not found")` where the route returned 404. The async database calls run on one private event loop inside the `cast_service` process.
- `cast_service`: FastAPI and uvicorn are removed. `app/main.py` is deleted; creating the `casts` table and `database.connect()` now happen on the first call in `casts.py`. `app/api/pyproject.toml` (new) sets the module name and version that Graftcode uses for the generated graft (`cast-service`, 1.0.0). `asyncpg` changed from 0.20.1 to 0.30.0, because `gg` loads the module with Python 3.10, where asyncpg 0.20.1 does not build.
- `movie_service/app/api/service.py` (caller): `is_cast_present()` calls `CastService.get_cast(cast_id)` from the generated graft `graft-pypi-cast-service` instead of `httpx.get(.../api/v1/casts/{id})`. A remote "Cast not found" gives `False`, as a 404 did before. If `cast_service` is down, the connection error propagates and the endpoint returns 500, as in the original. `CAST_SERVICE_HOST_URL` now holds the gateway address; the default is `ws://localhost:8002/ws`.
- `movie_service/requirements.txt`: `httpx` is replaced by `graft-pypi-cast-service==1.0.0`, and `asyncpg` is 0.30.0 (same reason as above). `.graftcode/` (binaries that `gg` extracts at startup) is added to `.gitignore`.
- Not changed: `docker-compose.yml`, the Dockerfiles and `nginx_config.conf`. The Docker/nginx setup was not converted or tested. `cast_service` is no longer reachable as REST under `/api/v1/casts`; use the graft (or Graftcode Vision at `http://localhost:8002`) instead.

Diff stats (`git diff --numstat 0aa80fe 93f5790`):

| Part | Files | Added | Removed |
|---|---|---|---|
| Caller (`movie_service/app/api/service.py`) | 1 | 12 | 5 |
| Caller dependencies (`movie_service/requirements.txt`) | 1 | 2 | 2 |
| Producer (`cast_service/app/api/casts.py`) | 1 | 35 | 18 |
| Producer FastAPI app removed (`cast_service/app/main.py`, deleted) | 1 | 0 | 20 |
| Producer module metadata (`cast_service/app/api/pyproject.toml`, new) | 1 | 4 | 0 |
| Producer dependencies (`cast_service/requirements.txt`) | 1 | 1 | 3 |
| `.gitignore` | 1 | 3 | 0 |
| **Total** (`git diff --shortstat 0aa80fe 93f5790`: 7 files changed, 57 insertions, 48 deletions) | 7 | 57 | 48 |

## How to run locally

Requirements: PostgreSQL with the databases and users from `docker-compose.yml` (`movie_db_dev`, `cast_db_dev`), Python 3.10 (the generated graft needs a newer Python than the original 3.8 image; 3.11 or newer works too), and `gg` ([install](https://github.com/grft-dev/graftcode); tested with Gateway 1.5.1).

```bash
git clone https://github.com/pladynski/fastapi-microservice.git
cd fastapi-microservice
python3.10 -m venv .venv && . .venv/bin/activate
pip install -r cast_service/requirements.txt
pip install -r movie_service/requirements.txt   # install asyncpg/httptools from wheels or a newer version if they fail to build

# terminal 1: cast_service, hosted by gg on ws://localhost:8002/ws
cd cast_service
DATABASE_URI=postgresql://cast_username:cast_password@localhost/cast_db_dev \
  gg --modules ./app/api/ --runtime python --port 8002 --httpPort 8012

# the graft comes from the Graftcode registry; use the index URL that gg prints when cast_service starts
pip install --extra-index-url <index URL printed by gg> graft-pypi-cast-service==1.0.0

# terminal 2: movie_service on http://localhost:8001, calling cast_service through the graft
cd ../movie_service
DATABASE_URI=postgresql://movie_username:movie_password@localhost/movie_db_dev \
CAST_SERVICE_HOST_URL=ws://localhost:8002/ws \
  uvicorn app.main:app --host 0.0.0.0 --port 8001

curl -X POST localhost:8001/api/v1/movies/ -H 'Content-Type: application/json' \
  -d '{"name":"The Matrix","plot":"Neo","genres":["Sci-Fi","Action"],"casts_id":[1]}'
```

Casts are created through the graft, for example from Python:

```python
from graft_pypi_cast_service import GraftConfig
from graft_pypi_cast_service.casts import CastService
GraftConfig.host = "ws://localhost:8002/ws"
GraftConfig.stateless = True
cast = CastService.create_cast("Keanu Reeves", "Canadian")
print(cast.id, cast.name)
```

`gg` loads the backend module in its own Python runtime, which must find `databases`, SQLAlchemy and asyncpg. Start `cast_service` with the virtual environment's packages on `PYTHONPATH` (`PYTHONPATH=<repo>/cast_service:<repo>/.venv/lib/python3.10/site-packages`). `gg` also needs the shared `libpython` of the interpreter. On the test machine Python came from `uv`, so `HYPERTUBE_PYTHON_RUNTIME_PATH=<python>/lib/libpython3.10.so` and `PYTHONHOME=<python>` were set. `movie_service` prints the configuration sources that the graft checks (`[GraftConfig] ...`) on the first call.

## Smoke test (2026-12-18)

The test ran from a fresh clone of this repository (commit `93f5790`) with Python 3.10.22 and Gateway 1.5.1, and compared the results with the upstream REST version (commit `0aa80fe`, Python 3.8.20 with the original pins). Each service ran as its own process: `gg` for `cast_service` (port 8002) and uvicorn for `movie_service` (port 8001), with PostgreSQL 17 on localhost.

- Processes in the Graftcode run: `gg` cast_service PID 654961, `movie_service` PID 655141. The established TCP connection to port 8002 belonged to `movie_service` (PID 655141) on the client side.
- The same sequence of 19 requests to `movie_service` (list, create with existing and missing casts, get, update, delete, invalid body, repeated delete) returned the same status codes and bodies as the REST version, for example `POST` with `casts_id [1,2]` -> `201 {"name":"The Matrix",...,"id":1}` and `POST` with `casts_id [1,99]` -> `404 {"detail":"Cast with given id:99 not found"}`. The final rows in both databases were the same.
- `cast_service` itself was called through the generated graft from a separate Python process: `create_cast` returned ids 1 and 2, `get_cast(1)` returned the cast, and `get_cast(99)` raised `HypertubeException` with `Cast not found` (REST: `201`, `201`, `200`, `404 {"detail":"Cast not found"}`).
- When `cast_service` was stopped, `POST /api/v1/movies/` and `PUT /api/v1/movies/1/` with casts returned `500` in both versions (REST: `httpx.exceptions.NetworkError`; Graftcode: `websockets.exceptions.WebSocketException`, connection to `ws://localhost:8002/ws` refused), while `GET /api/v1/movies/` and a `POST` with an empty `casts_id` still succeeded. After `cast_service` was restarted (`gg` PID 655332), creating a movie with a cast returned `201` again, and `movie_service` kept the same PID 655141.
- The repository has no tests.

Links: [graftcode.com](https://www.graftcode.com), [REST vs. Graftcode](https://www.graftcode.com/compare/rest), [quick start: expose a backend (Python)](https://github.com/grft-dev/graftcode-quick-start-guide/blob/main/2-expose-backend/python.md), [connect microservices (Python)](https://github.com/grft-dev/graftcode-quick-start-guide/blob/main/3-connect-microservices/python.md). Graftcode is free to use; only the Enterprise plan is paid.

---

# Python Microservice with FastAPI
Side project to build Python microservices with FastAPI

## How to run project
 - Make sure you have installed `docker` and `docker-compose`
 - Run `docker-compose up -d` or `docker compose up -d`

## Shutdown services
 - Run `docker-compose down` or `docker compose down`

## Components
- Nginx [PORT 8080] Use for reverse proxy to microservice
- Movie Service MS [PORT 8001]
- Cast Service MS [PORT 8002]

## สำหรับบุคคลชาวไทย
สำหรับบุคคลที่เห็นว่า Repository นี้เป็นประโยชน์ หรือสามารถนำไปต่อยอดได้  
ถ้าอยากจะสนับสนุน สามารถ Donate ได้ผ่านทางช่องทางนี้เลยครับ

### Prompt Pay QR
<img alt="Thanaphoom Babparn Promptpay QR Code cost 50 BAHT" src="./Thanaphoom-Babparn-PromptPayQR.jpg" width="400"/>
