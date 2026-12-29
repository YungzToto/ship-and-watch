#!/usr/bin/env bash
# Deploy a new tag; if smoke tests fail, roll back to .last_good_tag.
set -euo pipefail

SERVICE="demo-api"
NEW_TAG="${1:?usage: deploy.sh <tag>}"
COMPOSE_FILE="${COMPOSE_FILE:-deploy/docker-compose.yml}"
LAST_GOOD_FILE=".last_good_tag"

PREVIOUS_TAG=""
if [[ -f "$LAST_GOOD_FILE" ]]; then
  PREVIOUS_TAG="$(cat "$LAST_GOOD_FILE")"
fi

echo "==> Deploying $SERVICE:$NEW_TAG"
export IMAGE_TAG="$NEW_TAG"
docker compose -f "$COMPOSE_FILE" up -d --build

echo "==> Waiting for health endpoint..."
if ! docker compose -f "$COMPOSE_FILE" run --rm smoke python smoke_test.py --config config/shipwatch.yaml; then
  echo "!! Smoke tests failed."
  if [[ -n "$PREVIOUS_TAG" && "${ROLLBACK_ENABLED:-true}" == "true" ]]; then
    echo "==> Rolling back to $SERVICE:$PREVIOUS_TAG"
    export IMAGE_TAG="$PREVIOUS_TAG"
    docker compose -f "$COMPOSE_FILE" up -d --build
    docker compose -f "$COMPOSE_FILE" run --rm smoke python smoke_test.py --config config/shipwatch.yaml || true
    echo "==> Rollback complete."
  else
    echo "!! No previous tag available; manual intervention required."
  fi
  exit 1
fi

echo "$NEW_TAG" > "$LAST_GOOD_FILE"
echo "==> Deploy succeeded: $NEW_TAG recorded as last good."
