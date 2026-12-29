#!/usr/bin/env bash
# Builds the image, runs it locked down and tries it like a user would. Copyright (c) 2026 Mohammed Aflah. MIT.
# Leaves the container running, so it can be timed afterwards.
set -euo pipefail
image=bikeops-service
site=http://127.0.0.1:8000
question='{"at":"2012-04-03T17:00","temp_c":18,"humidity":50,"wind_kmh":12}'

fail() { echo "FAILED: $1" >&2; docker logs bikeops >&2; exit 1; }
field() { python3 -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
version() { curl -sf "$site/health" | field version; }
# The service looks at the registry every five seconds, so give it twenty.
wait_for() { for _ in $(seq 20); do [ "$($1)" = "$2" ] && return; sleep 1; done; fail "$1 never became $2"; }
load_failures() { curl -sf "$site/metrics" | awk '/^bikeops_model_load_failures_total/ {print ($2 > 0)}'; }

echo "Running the weekly job for the first weeks of 2012"
rm -rf registry
for week in $(seq 0 15); do
  python -m bikeops.cli run --week "$(date -d "2012-01-02 +$week weeks" +%F)"
done

docker build --tag "$image" .
docker rm --force bikeops >/dev/null 2>&1 || true
docker run --detach --name bikeops --publish 127.0.0.1:8000:8000 --volume "$PWD/registry:/app/registry:ro" \
  --read-only --cap-drop ALL --security-opt no-new-privileges --memory 512m "$image"
curl -sf --retry 30 --retry-all-errors --retry-delay 1 "$site/health" >/dev/null || fail "the service did not start"

[ "$(docker exec bikeops id -u)" = 10001 ] || fail "the service runs as the wrong user"
newest=$(python -m bikeops.cli status | awk '/^Live version/ {print $3}')
[ "$(version)" = "$newest" ] || fail "the service is not on version $newest"
before=$(curl -sf "$site/predict" -H 'Content-Type: application/json' -d "$question" | field rentals)
echo "Version $newest forecasts $before rentals"
refused=$(curl -s -o /dev/null -w '%{http_code}' "$site/predict" -H 'Content-Type: application/json' -d '{"temp_c":999}')
[ "$refused" = 422 ] || fail "a bad question got $refused"

python -m bikeops.cli rollback
older=$(python -m bikeops.cli status | awk '/^Live version/ {print $3}')
[ "$older" != "$newest" ] || fail "the rollback changed nothing"
wait_for version "$older"

# Damage the newest version, then point the registry at it by hand, as a careless person might.
pointer=registry/live.json
model=registry/versions/$(printf '%04d' "$newest")/model.json
cp "$pointer" pointer.keep && cp "$model" model.keep
echo ' ' >> "$model"
python - "$newest" <<'PY'
import json, pathlib, sys
pointer = pathlib.Path("registry/live.json")
state = json.loads(pointer.read_text())
state["line"].append(int(sys.argv[1]))
pointer.write_text(json.dumps(state))
PY
wait_for load_failures 1
[ "$(version)" = "$older" ] || fail "a damaged version is serving"
mv model.keep "$model"
wait_for version "$newest"
mv pointer.keep "$pointer"
wait_for version "$older"
echo "The container passed. Image size: $(docker image inspect "$image" --format '{{.Size}}') bytes"
