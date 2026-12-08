# syntax=docker/dockerfile:1
# Backups diários do PostgreSQL (pg_dump da mesma versão do servidor) com retenção e cópia
# externa opcional (rclone). Script: backup.sh.
FROM timescale/timescaledb:latest-pg18
RUN apk add --no-cache rclone tzdata openssl
COPY backup.sh /usr/local/bin/backup.sh
RUN chmod 0755 /usr/local/bin/backup.sh
ENTRYPOINT ["/usr/local/bin/backup.sh"]
CMD ["laco"]
