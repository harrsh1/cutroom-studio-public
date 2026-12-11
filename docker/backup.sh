#!/bin/sh
set -eu
umask 077
while true; do
  file="/backups/studio-$(date -u +%Y%m%dT%H%M%SZ).dump"
  pg_dump -Fc --no-owner -f "$file.partial"
  pg_restore -l "$file.partial" > /dev/null
  mv "$file.partial" "$file"
  find /backups -name 'studio-*.dump' -mtime +14 -delete
  sleep 86400
done
