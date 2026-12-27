param(
  [Parameter(Mandatory=$true)][string]$BackupFile,
  [switch]$ConfirmRestore
)
$ErrorActionPreference = "Stop"
if (-not $ConfirmRestore) { throw "Restore is destructive. Re-run with -ConfirmRestore after verifying the backup and target database." }
if (-not (Test-Path -LiteralPath $BackupFile -PathType Leaf)) { throw "Backup file not found: $BackupFile" }
$container = "researchos-postgres"
$remote = "/tmp/researchos-restore.dump"
Write-Warning "This replaces objects in the ResearchOS database. Stop the API and worker before proceeding."
podman cp (Resolve-Path -LiteralPath $BackupFile).Path "${container}:$remote"
if ($LASTEXITCODE -ne 0) { throw "Could not copy backup into PostgreSQL container" }
podman exec $container pg_restore -U researchos -d researchos --clean --if-exists --no-owner $remote
$restoreCode = $LASTEXITCODE
podman exec $container rm -f $remote | Out-Null
if ($restoreCode -ne 0) { throw "pg_restore failed with exit code $restoreCode" }
Write-Host "Restore command completed. Verify migrations, row counts, project access, and application health before reopening traffic."
