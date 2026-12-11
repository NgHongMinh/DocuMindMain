#!/bin/sh
set -eu

if [ -n "${POSTGRES_TEST_DB:-}" ] && [ "$POSTGRES_TEST_DB" != "$POSTGRES_DB" ]; then
    echo "CREATE DATABASE :\"test_db\";" | psql -v ON_ERROR_STOP=1 \
        --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v test_db="$POSTGRES_TEST_DB"
fi
