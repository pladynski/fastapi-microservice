FROM python:3.13.1-bookworm

WORKDIR /code

COPY ./requirements.txt /code/requirements.txt

RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

COPY . /code/

# Feel free to adjust port number & workers
CMD ["fastapi", "run", "app/main.py", "--workers", "4", "--port", "8000"]