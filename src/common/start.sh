#!/bin/bash

SERVER_NAME=$1

SCRIPT_PATH=`dirname "$0"`
SCRIPT_PATH_DIR=`realpath $SCRIPT_PATH`
PROJ_ROOT=${SCRIPT_PATH_DIR%common}

pushd ${PROJ_ROOT}app/${SERVER_NAME}/scripts/
pwd
source ./env_config.sh

echo "Starting server ..."
pushd ${PROJ_ROOT%src/}
#source .venv/bin/activate
#pip install uv
#uv lock
#uv sync
#export UVLOOP_NO_EXTENSIONS=1
#python -c "import os; print('UVLOOP_NO_EXTENSIONS =', os.getenv('UVLOOP_NO_EXTENSIONS'))"

nohup gunicorn src.app.main:app -w 3 --threads 6 \
-n "${SERVER_NAME}" \
-b "0.0.0.0:${SERVER_PORT}" \
-k "uvicorn.workers.UvicornWorker" > ${SERVER_NAME}_nohup.out 2>&1 < /dev/null &

sleep 10

ps -ef --forest | grep ${SERVER_NAME} | grep "gunicorn" | grep -v 'grep'
test $? -eq 0 && echo "Start successfully !" || { echo "Start failed."; exit 1; }

