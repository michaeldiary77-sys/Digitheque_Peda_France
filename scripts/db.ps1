# Commandes de base de donnees (venv active, depuis n'importe quel dossier).
# Utilisation :  .\scripts\db.ps1 upgrade | downgrade | heads | current | reset-test
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("upgrade", "downgrade", "heads", "current", "reset-test")]
    [string]$commande
)
Set-Location (Split-Path $PSScriptRoot -Parent)
switch ($commande) {
    "upgrade"    { alembic upgrade head }
    "downgrade"  { alembic downgrade -1 }
    "heads"      { alembic heads }
    "current"    { alembic current }
    "reset-test" { python scripts/reset_test.py }
}
