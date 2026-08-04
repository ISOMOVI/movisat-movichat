#!/bin/bash
DEST=/home/claude/backups/movichat
mkdir -p $DEST
PGPASSWORD=ia_movichat_2026 pg_dump -U ia_movichat -h 127.0.0.1 ia_agente_movichat | gzip > $DEST/movichat_$(date +%Y%m%d_%H%M).sql.gz
find $DEST -name '*.sql.gz' -mtime +7 -delete
echo "$(date) backup OK: $(ls -lh $DEST/movichat_$(date +%Y%m%d)*.sql.gz 2>/dev/null | tail -1 | awk '{print $5, $9}')"
