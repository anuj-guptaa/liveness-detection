FROM python:3.11-bookworm

WORKDIR /usr/liveness-backend

EXPOSE 8000

RUN apt-get update -y \
  && apt install libgl1-mesa-glx -y \
  && apt-get install 'ffmpeg' 'libsm6' 'libxext6'  -y 

RUN pip install pipenv
COPY ./src/Pipfile* .
RUN mkdir .venv
RUN pipenv install 
# COPY ./src .
ENV TZ=Asia/Bangkok

CMD pipenv run uvicorn app:app --reload --host 0.0.0.0 
# CMD tail -f /dev/null 
