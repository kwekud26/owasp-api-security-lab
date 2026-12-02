#!/bin/sh
(
    set -eu
    : "${LAB_POSTGRES_PASSWORD:?Set a password for the lab database role}"
    if [ "$LAB_POSTGRES_PASSWORD" = "$POSTGRES_PASSWORD" ]; then
        echo 'The database administration and application passwords must differ.' >&2
        exit 1
    fi

    psql --no-psqlrc --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv lab_role_password LAB_POSTGRES_PASSWORD
BEGIN;
CREATE ROLE lab LOGIN PASSWORD :'lab_role_password';
ALTER DATABASE helpdesk OWNER TO lab;
REVOKE CONNECT ON DATABASE helpdesk FROM PUBLIC;
COMMIT;
SQL
)
