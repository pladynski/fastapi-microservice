# Opportunity service

TBC

## Run service

### Create virtual environment

```shell
python -m venv venv
```

### Activate venv

#### Windows

```shell
.\venv\Scripts\activate
```

#### Linux

```shell
source ./venv/bin/activate
```

### Install dependencies

```shell
pip install -r requirements.txt
```

### Start Server

```shell
# Dev mode
fastapi dev app/main.py
# Prod mode
fastapi run app/main.py
```

## Deactivate virtual environment

```shell
deactivate
```
