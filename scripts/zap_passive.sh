#!/usr/bin/env bash
set -euo pipefail
image="ghcr.io/zaproxy/zaproxy:stable"
work="$(mktemp -d)"
network="helpdesk-passive-$$"
container="helpdesk-passive-api-$$"
cleanup() {
    docker rm -f "$container" >/dev/null 2>&1 || true
    docker network rm "$network" >/dev/null 2>&1 || true
    rm -f -- "$work/passive.yml" "$work/zap-passive.json"
    rmdir -- "$work"
}
trap cleanup EXIT
mkdir -p output
docker pull "$image"
cp security/zap-passive.yml "$work/passive.yml"
chmod 777 "$work"
docker network create --internal "$network" >/dev/null
export LAB_SIGNING_KEY
LAB_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker run --detach --name "$container" --network "$network" --network-alias lab-api \
    -e LAB_SIGNING_KEY -e LAB_ENVIRONMENT=local helpdesk-lab:ci >/dev/null
unset LAB_SIGNING_KEY
for _ in {1..35}; do
    if [[ "$(docker inspect --format '{{.State.Health.Status}}' "$container")" == healthy ]]; then
        break
    fi
    sleep 2
done
test "$(docker inspect --format '{{.State.Health.Status}}' "$container")" = healthy
result=0
docker run --rm --network "$network" --mount "type=bind,source=$work,target=/zap/wrk" \
    "$image" zap.sh -cmd -autorun /zap/wrk/passive.yml || result=$?
if [[ -s "$work/zap-passive.json" ]]; then
    cp "$work/zap-passive.json" output/zap-passive.json
elif [[ "$result" == 0 ]]; then
    result=1
fi
exit "$result"
