#!/usr/bin/env bash
set -euo pipefail
image="ghcr.io/zaproxy/zaproxy:stable"
network="helpdesk-passive-$$"
container="helpdesk-passive-api-$$"
scanner="helpdesk-passive-zap-$$"
cleanup() {
    docker rm -f "$scanner" "$container" >/dev/null 2>&1 || true
    docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT
mkdir -p output
docker pull "$image"
docker network create --internal "$network" >/dev/null
export LAB_SIGNING_KEY
LAB_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker run --detach --name "$container" --network "$network" --network-alias lab-api \
    --read-only --tmpfs /tmp --tmpfs /srv/lab/data:uid=10001,gid=10001,mode=0700 \
    --cap-drop ALL --security-opt no-new-privileges:true \
    -e LAB_SIGNING_KEY -e LAB_ENVIRONMENT=local helpdesk-lab:ci >/dev/null
unset LAB_SIGNING_KEY
for _ in {1..35}; do
    if [[ "$(docker inspect --format '{{.State.Health.Status}}' "$container")" == healthy ]]; then
        break
    fi
    sleep 2
done
test "$(docker inspect --format '{{.State.Health.Status}}' "$container")" = healthy
docker create --name "$scanner" --network "$network" \
    "$image" zap.sh -cmd -autorun /tmp/passive.yml >/dev/null
docker cp security/zap-passive.yml "$scanner:/tmp/passive.yml"
result=0
docker start --attach "$scanner" || result=$?
docker cp "$scanner:/tmp/zap-passive.json" output/zap-passive.json
test -s output/zap-passive.json
exit "$result"
