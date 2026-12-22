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
if [ "${LOAD_DEMO_DATA:-0}" = "1" ]; then

    USER_COUNT=$(python manage.py shell -v 0 -c "from django.contrib.auth import get_user_model; print(get_user_model().objects.count())")

    if [ "$USER_COUNT" = "0" ]; then

        echo "Importing demo data..."

        python manage.py dumpdata \
            --database=demo_source \
            --natural-foreign \
            --exclude contenttypes \
            --exclude auth.permission \
            --exclude admin.logentry \
            --exclude sessions.session \
            --output /tmp/demo_data.json

        if [ -d media ]; then
            cp -rn media/. /data/media/
        fi

        python manage.py loaddata /tmp/demo_data.json

        rm -f /tmp/demo_data.json

        echo "Demo data imported successfully."

    else
        echo "Database already contains users. Skipping import."
    fi

fi

python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 1 \
    --threads 4 \
    --timeout 300
