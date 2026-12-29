#!/usr/bin/env bash
# `docker compose` contra el entorno de desarrollo (proyecto `oikos-dev`), nunca producción.
# Uso: scripts/dev.sh up -d | logs -f backend | exec backend ... | down
# Los secretos salen de `.env.dev` en la raíz del checkout; desde un worktree sin archivo propio
# se usa el del checkout principal. Ver docs/agents/entorno-y-tests.md.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
env_file="$root/.env.dev"

if [ ! -f "$env_file" ]; then
  main=$(dirname "$(git -C "$root" rev-parse --path-format=absolute --git-common-dir)")
  env_file="$main/.env.dev"
  if [ ! -f "$env_file" ]; then
    echo "Falta $env_file (POSTGRES_PASSWORD y SECRET_KEY de desarrollo)." >&2
    echo "Cómo crearlo: docs/agents/entorno-y-tests.md, sección \"Correr\"." >&2
    exit 1
  fi
fi

# -p explícito: COMPOSE_PROJECT_NAME en el shell le ganaría al `name:` de docker-compose.dev.yml.
exec docker compose -p oikos-dev --env-file "$env_file" \
  -f "$root/docker-compose.yml" -f "$root/docker-compose.dev.yml" "$@"
