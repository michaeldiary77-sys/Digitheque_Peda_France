<#
.SYNOPSIS
    Crée, supprime ou vide la base de test `plateforme_test` (jamais autoped_dev).
.EXAMPLE
    .\scripts\db.ps1 -Action Empty
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Create', 'Drop', 'Empty')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$base = 'plateforme_test'

$psql = (Get-Command psql -ErrorAction SilentlyContinue).Source
if (-not $psql) {
    $psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
}
if (-not (Test-Path $psql)) {
    throw "psql introuvable. Ajoute le dossier bin de PostgreSQL au PATH ou installe PostgreSQL 18."
}

# Le mot de passe n'est jamais écrit dans le script : variable d'environnement ou saisie.
if (-not $env:PGPASSWORD) {
    $secure = Read-Host "Mot de passe PostgreSQL (utilisateur postgres)" -AsSecureString
    $env:PGPASSWORD = [System.Net.NetworkCredential]::new('', $secure).Password
}

$argumentsAdmin = @('-h', 'localhost', '-p', '5432', '-U', 'postgres', '-d', 'postgres', '-v', 'ON_ERROR_STOP=1')

function Get-BaseExiste {
    $resultat = & $psql @argumentsAdmin -tAc "SELECT 1 FROM pg_database WHERE datname = '$base'"
    return [bool]$resultat
}

function Remove-BaseTest {
    if (Get-BaseExiste) {
        & $psql @argumentsAdmin -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$base' AND pid <> pg_backend_pid();" | Out-Null
        & $psql @argumentsAdmin -c "DROP DATABASE $base;"
        Write-Host "Base $base supprimée."
    }
    else {
        Write-Host "Base $base absente, rien à supprimer."
    }
}

function New-BaseTest {
    if (Get-BaseExiste) {
        Write-Host "Base $base déjà présente."
    }
    else {
        & $psql @argumentsAdmin -c "CREATE DATABASE $base;"
        Write-Host "Base $base créée."
    }
}

switch ($Action) {
    'Create' { New-BaseTest }
    'Drop'   { Remove-BaseTest }
    'Empty'  { Remove-BaseTest; New-BaseTest }
}
