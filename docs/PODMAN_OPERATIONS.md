# Podman operations

## Start and stop

```powershell
podman machine start
podman-compose -f podman-compose.yml up --build -d
podman-compose -f podman-compose.yml ps
podman-compose -f podman-compose.yml logs -f api worker
podman-compose -f podman-compose.yml down
```

Do not use `down -v` unless intentionally deleting PostgreSQL, Redis, and ResearchOS data volumes.

## PostgreSQL backup

Run while the stack is healthy:

```powershell
.\ops\backup.ps1
```

The script creates a PostgreSQL custom-format dump under `backups/` and prints its SHA-256 hash. Copy backups to encrypted off-host storage and test restoration regularly. A local backup on the same machine is not disaster recovery.

## PostgreSQL restore

Stop API and worker writes first. Verify the backup and take a separate pre-restore backup. Then explicitly confirm the destructive restore:

```powershell
podman-compose -f podman-compose.yml stop api worker
.\ops\restore.ps1 -BackupFile .\backups\researchos-YYYYMMDD-HHMMSS.dump -ConfirmRestore
podman-compose -f podman-compose.yml up -d api worker
```

Verify migration head, representative project/dataset/manuscript records, permissions, and `/health/ready`. The restore script deliberately requires `-ConfirmRestore`.

## Health

- `GET /health/live`: process liveness.
- `GET /health/ready`: database and Redis readiness; returns HTTP 503 if either dependency is unavailable.

## Operational limitations

These scripts provide an operator-run local backup/restore path only. They do not provide automated retention, off-site replication, encryption-at-rest policy, point-in-time recovery, object-storage lifecycle, disaster-recovery SLAs, or a completed restore drill. Treat manuscripts, source PDFs, datasets and backups as sensitive research data.
