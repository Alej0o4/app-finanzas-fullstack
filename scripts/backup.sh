#!/usr/bin/env bash
# Saca un backup ahora mismo, sin esperar el intervalo mínimo (por ejemplo, antes de desplegar una
# migración). Corre el servicio `backup` de docker-compose.yml, así que valida, sube y rota igual que
# el automático. Desde la raíz del repo:
#   ./scripts/backup.sh
#
# Restaurar un backup: ver scripts/restore.sh.
set -euo pipefail

exec docker compose run --rm --build -e BACKUP_MIN_INTERVAL_HOURS=0 backup
