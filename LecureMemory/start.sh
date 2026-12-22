#!/bin/bash

set -e

if [ "${RAILWAY_VOLUME_MOUNT_PATH:-}" != "/data" ]; then
    echo "Persistent volume is missing."
    exit 1
fi

mkdir -p /data/media/avatars
mkdir -p /data/media/lectures/pdfs
mkdir -p /data/media/lectures/videos
mkdir -p /data/media/lectures/enhanced

python manage.py migrate --noinput

python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 1 \
    --threads 4 \
    --timeout 300
    