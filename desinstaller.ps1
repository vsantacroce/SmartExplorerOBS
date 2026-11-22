# desinstaller.ps1 — retire la liaison Brave et le programme. Les documents (dossier d'arrivée) et le vault ne sont jamais touchés.
$ErrorActionPreference = 'Stop'
$Prog     = Join-Path $env:LOCALAPPDATA 'SmartExplorerOBS'
$HostName = 'com.envoyer_obsidian.relais'

foreach ($base in @('HKCU:\Software\BraveSoftware\Brave-Browser\NativeMessagingHosts', 'HKCU:\Software\Google\Chrome\NativeMessagingHosts')) {
    $cle = "$base\$HostName"
    if (Test-Path $cle) { Remove-Item -Path $cle -Force; Write-Host "Liaison retirée : $cle" }
}
$r = Read-Host "Supprimer aussi le programme dans $Prog ? Les documents convertis (Documents\Obsidian-Arrivée) sont conservés. [o/N]"
if ($r -match '^[oOyY]') { Remove-Item -Recurse -Force $Prog; Write-Host "Programme supprimé." }
Write-Host "Pensez à retirer l'extension dans brave://extensions."
