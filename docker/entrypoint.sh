#!/bin/sh
# Apply migrations and collect static before handing off to the CMD.
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
