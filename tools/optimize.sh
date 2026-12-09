#!/usr/bin/env bash
# Home hub tune-up for Home Assistant's config. Safe to run more than once.
# Run on the mini PC:  sudo bash ~/homehub/ha-config/www/panel/tools/optimize.sh
# Preview only:        sudo bash ~/homehub/ha-config/www/panel/tools/optimize.sh --dry-run
#
#  1. Backs up the config folder (not the history database) to ~/homehub/backups/
#  2. Merges duplicate top-level keys in configuration.yaml (e.g. two shell_command: blocks)
#  3. Adds a lighter history database: 5 days, noisy entities left out (only if not set already)
#  4. Checks the config with Home Assistant itself; if the check fails, puts the old file back
#  5. Restarts Home Assistant and prints a report

DRY=0; [ "$1" = "--dry-run" ] && DRY=1
[ "$(id -u)" = 0 ] || [ $DRY = 1 ] || { echo "Run it with sudo:  sudo bash $0"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
HUB="$(realpath "$HERE/../../../..")"          # .../homehub
CFG="$HUB/ha-config"
YAML="$CFG/configuration.yaml"
[ -f "$YAML" ] || { echo "Can't find $YAML"; exit 1; }
STAMP="$(date +%Y%m%d-%H%M)"
say(){ echo; echo "== $*"; }

say "1/5 Backup"
if [ $DRY = 1 ]; then echo "would back up $CFG to $HUB/backups/config-$STAMP.tgz"
else
  mkdir -p "$HUB/backups"
  tar --exclude='home-assistant_v2.db*' --exclude='ha-config/backups' --exclude='*.log*' --exclude='ha-config/www/panel/.git' \
      -czf "$HUB/backups/config-$STAMP.tgz" -C "$HUB" ha-config || { echo "Backup failed, stopping."; exit 1; }
  cp "$YAML" "$YAML.before-optimize-$STAMP"
  ls -t "$HUB"/backups/config-*.tgz 2>/dev/null | tail -n +6 | xargs -r rm -f     # keep the last 5
  echo "saved $HUB/backups/config-$STAMP.tgz"
fi

say "2-3/5 configuration.yaml"
if [ $DRY = 1 ]; then python3 "$HERE/ha_config_fix.py" "$YAML" --dry-run; exit $?; fi
python3 "$HERE/ha_config_fix.py" "$YAML"; rc=$?
[ $rc = 0 ] || { echo "Nothing was changed (see above)."; exit $rc; }
if cmp -s "$YAML" "$YAML.before-optimize-$STAMP"; then
  rm -f "$YAML.before-optimize-$STAMP"; echo; echo "Config already tidy. Nothing to restart."; exit 0
fi

say "4/5 Checking the config with Home Assistant"
if ! docker exec homeassistant python -m homeassistant --script check_config -c /config >/tmp/ha-check.txt 2>&1 \
   || grep -qiE "invalid config|failed config|^ *ERROR" /tmp/ha-check.txt; then
  cat /tmp/ha-check.txt | tail -20
  cp "$YAML.before-optimize-$STAMP" "$YAML"
  echo; echo "The check failed, so the old configuration.yaml was put back. Nothing else changed."; exit 1
fi
echo "config OK"

say "5/5 Restarting Home Assistant"
cd "$HUB" && docker compose restart homeassistant >/dev/null && echo "restarted (back in about 2 minutes)"
echo; echo "Done. Old file kept as $(basename "$YAML.before-optimize-$STAMP")."
