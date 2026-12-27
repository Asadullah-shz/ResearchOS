param(
  [string]$BackupDirectory = ".\backups"
)
$ErrorActionPreference = "Stop"
$container = "researchos-postgres"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
New-Item -ItemType Directory -Force -Path $BackupDirectory | Out-Null
$backupPath = Join-Path $BackupDirectory "researchos-$stamp.dump"
Write-Host "Creating PostgreSQL custom-format backup..."
podman exec $container pg_dump -U researchos -d researchos -Fc -f /tmp/researchos-backup.dump
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
podman cp "${container}:/tmp/researchos-backup.dump" $backupPath
if ($LASTEXITCODE -ne 0) { throw "Could not copy backup from PostgreSQL container" }
podman exec $container rm -f /tmp/researchos-backup.dump | Out-Null
Get-FileHash -Algorithm SHA256 $backupPath | Format-List
Write-Host "Backup created: $backupPath"
