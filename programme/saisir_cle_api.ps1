# saisir_cle_api.ps1 — enregistre la clé API Anthropic pour « Envoyer vers Obsidian ».
# La clé est tapée ici, masquée, et stockée dans une variable d'environnement de VOTRE compte Windows
# (ANTHROPIC_API_KEY). Elle n'est écrite dans aucun fichier, ni affichée.

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Prog   = Join-Path $env:LOCALAPPDATA 'EnvoyerObsidian'
$Config = Join-Path $Prog 'config.json'

function Poser-Facturation($mode) {
    if (-not (Test-Path $Config)) {
        Write-Host "  (Le programme n'est pas encore installé : l'installateur proposera la facturation « $mode ».)"
        return
    }
    $c = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    $c | Add-Member -NotePropertyName facturation -NotePropertyValue $mode -Force
    [System.IO.File]::WriteAllText($Config, ($c | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding $false))
    Write-Host "  Conversions facturées : $mode" -ForegroundColor Green
}

Write-Host ""
Write-Host "Clé API Anthropic — Envoyer vers Obsidian" -ForegroundColor Cyan
Write-Host "Créez une clé sur https://platform.claude.com (Settings > API keys), puis collez-la ici."
Write-Host "La saisie est masquée. Laissez vide pour ne rien changer ; tapez « abonnement » pour revenir à l'abonnement Claude."
Write-Host ""

$actuelle = [Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')
if ($actuelle) { Write-Host "  Une clé est déjà enregistrée (se termine par …$($actuelle.Substring([Math]::Max(0, $actuelle.Length - 4))))." }

$s = Read-Host "  Clé API" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
try { $cle = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr).Trim() }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }

if ($cle -eq '') {
    Write-Host "  Rien n'a été changé."
} elseif ($cle -eq 'abonnement') {
    Poser-Facturation 'abonnement'
} elseif ($cle -notmatch '^sk-ant-[A-Za-z0-9_\-]{20,}$') {
    Write-Host "  Ce texte ne ressemble pas à une clé API Anthropic (elle commence par sk-ant-). Rien n'a été enregistré." -ForegroundColor Yellow
} else {
    [Environment]::SetEnvironmentVariable('ANTHROPIC_API_KEY', $cle, 'User')
    Write-Host "  Clé enregistrée (…$($cle.Substring($cle.Length - 4)))." -ForegroundColor Green
    Poser-Facturation 'api'
}
$cle = $null
Write-Host ""
Read-Host "Appuyez sur Entrée pour fermer"
