#!/bin/sh
set -eu

export PYTHONPATH="/app:/app/storage:/app/rest${PYTHONPATH:+:$PYTHONPATH}"

if [ "${RUN_ENTRYPOINT_BOOTSTRAP:-false}" = "true" ]; then
    /app/docker/app/bootstrap.sh
fi

exec "$@"