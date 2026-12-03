#!/usr/bin/env bash
# Idempotent cron installer for openabundance.au automated data refreshes on bhzone.
#
# Installs a clean, marker-bounded block into the current user's crontab running
# inside the openabundance-web container (using `docker exec -u 0` so refreshed
# 0644 JSONs write cleanly to the bind-mounted ./data/processed and ./data/cache
# volumes while server/app.py continues running unprivileged as appuser).
#
# Target schedule (AEST = UTC+10, year-round):
#   - Daily:   06:15 AEST (20:15 UTC) — WA FuelWatch, AIP TGP, CDR Energy/Banking, AEMO 24h, Sub-Division Index
#   - Weekly:  04:00 AEST Sunday (18:00 UTC Saturday) — Live DAs, Parliament Handbook/Hansard/Votes, AusTender
#   - Monthly: 03:00 AEST 1st of month (17:00 UTC on the last day -> 17:00 UTC 1st is 03:00 AEST 2nd; or 03:00 AEST 1st directly if host TZ is AEST)
#
# Usage:
#   bash deploy/install_refresh_cron.sh [--dry-run] [--tz auto|utc|aest] [--container openabundance-web] [--log-dir /opt/compose/baseline-abundance/logs]

set -euo pipefail

DRY_RUN=0
TZ_MODE="auto"
CONTAINER="openabundance-web"
LOG_DIR="/opt/compose/baseline-abundance/logs"
MARKER_BEGIN="# BEGIN OPENABUNDANCE REFRESH"
MARKER_END="# END OPENABUNDANCE REFRESH"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --tz)
      TZ_MODE="${2:-auto}"
      shift 2
      ;;
    --container)
      CONTAINER="${2:-openabundance-web}"
      shift 2
      ;;
    --log-dir)
      LOG_DIR="${2:-/opt/compose/baseline-abundance/logs}"
      shift 2
      ;;
    -h|--help)
      sed -n '2,20p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ "$TZ_MODE" == "auto" ]]; then
  HOST_TZ="$(date +%Z 2>/dev/null || echo UTC)"
  if [[ "$HOST_TZ" == "AEST" || "$HOST_TZ" == "AEDT" ]]; then
    TZ_MODE="aest"
  else
    TZ_MODE="utc"
  fi
fi

if [[ "$TZ_MODE" == "aest" ]]; then
  DAILY_SPEC="15 6 * * *"
  WEEKLY_SPEC="0 4 * * 0"
  MONTHLY_SPEC="0 3 1 * *"
  TZ_NOTE="Host timezone is AEST/AEDT (schedules match local AEST wall clock)"
else
  # AEST is UTC+10: 06:15 AEST = 20:15 UTC; 04:00 AEST Sun = 18:00 UTC Sat; 03:00 AEST 2nd (17:00 UTC 1st)
  DAILY_SPEC="15 20 * * *"
  WEEKLY_SPEC="0 18 * * 6"
  MONTHLY_SPEC="0 17 1 * *"
  TZ_NOTE="Host timezone is UTC (20:15 UTC = 06:15 AEST daily, 18:00 UTC Sat = 04:00 AEST Sun, 17:00 UTC 1st = 03:00 AEST 2nd)"
fi

LOG_FILE="${LOG_DIR}/refresh.log"
DOCKER_BIN="$(command -v docker 2>/dev/null || echo /usr/bin/docker)"

CRON_BLOCK="$(cat <<EOF
${MARKER_BEGIN}
# ${TZ_NOTE}
${DAILY_SPEC} ${DOCKER_BIN} exec -u 0 ${CONTAINER} python3 /app/pipeline/refresh_all.py --tier daily >> ${LOG_FILE} 2>&1
${WEEKLY_SPEC} ${DOCKER_BIN} exec -u 0 ${CONTAINER} python3 /app/pipeline/refresh_all.py --tier weekly >> ${LOG_FILE} 2>&1
${MONTHLY_SPEC} ${DOCKER_BIN} exec -u 0 ${CONTAINER} python3 /app/pipeline/refresh_all.py --tier monthly >> ${LOG_FILE} 2>&1
${MARKER_END}
EOF
)"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[install_refresh_cron][dry-run] Would ensure log dir: ${LOG_DIR}"
  echo "[install_refresh_cron][dry-run] Would install crontab block:"
  echo "${CRON_BLOCK}"
  exit 0
fi

mkdir -p "${LOG_DIR}"
touch "${LOG_FILE}"

EXISTING="$(crontab -l 2>/dev/null || true)"
CLEANED="$(printf '%s\n' "${EXISTING}" | awk -v b="${MARKER_BEGIN}" -v e="${MARKER_END}" '
  $0 == b { skip = 1; next }
  $0 == e { skip = 0; next }
  !skip { print }
')"

# Trim trailing blank lines cleanly before appending
NEW_CRONTAB="$(printf '%s\n\n%s\n' "$(printf '%s' "${CLEANED}" | sed -e :a -e '/^\n*$/{$d;N;ba' -e '}')" "${CRON_BLOCK}")"
printf '%s\n' "${NEW_CRONTAB}" | crontab -

echo "[install_refresh_cron] Installed openabundance refresh schedule (${TZ_MODE}):"
crontab -l | awk -v b="${MARKER_BEGIN}" -v e="${MARKER_END}" '$0 == b { p = 1 } p { print } $0 == e { p = 0 }'
