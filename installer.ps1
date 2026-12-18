# installer.ps1 — installe « SmartExplorerOBS » (MVP) pour l'utilisateur courant.
# Aucun droit administrateur requis. Relançable sans risque : la configuration et les documents sont conservés.

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Source   = $PSScriptRoot
$Prog     = Join-Path $env:LOCALAPPDATA 'SmartExplorerOBS'
$HostName = 'com.envoyer_obsidian.relais'
$ExtId    = 'bifccdcndghdcckjmpfmkebfnfgjknmh'
$Utf8     = New-Object System.Text.UTF8Encoding $false

function Titre($t) { Write-Host ""; Write-Host "== $t ==" -ForegroundColor Magenta }
function Ok($t)    { Write-Host "  OK  $t" -ForegroundColor Green }
function Info($t)  { Write-Host "  ... $t" }
function Alerte($t){ Write-Host "  !!  $t" -ForegroundColor Yellow }
function Demander($q, $defautOui = $true) {
    $suffixe = '[o/N]'; if ($defautOui) { $suffixe = '[O/n]' }
    $r = Read-Host "  ?   $q $suffixe"
    if ($r -eq '') { return $defautOui }
    return ($r -match '^[oOyY]')
}
function Ecrire($chemin, $texte) { [System.IO.File]::WriteAllText($chemin, $texte, $Utf8) }

Write-Host "Installation de « SmartExplorerOBS » (MVP)" -ForegroundColor Cyan
Write-Host "Programme : $Prog"

# ── 1. Python ─────────────────────────────────────────────────────
Titre "Python"
$py = $null
foreach ($c in @('python', 'py')) {
    if (Get-Command $c -ErrorAction SilentlyContinue) {
        try { $py = (& $c -c "import sys;print(sys.executable)").Trim(); break } catch {}
    }
}
if (-not $py) { throw "Python est introuvable. Installez Python 3.11 ou plus récent depuis python.org, puis relancez." }
$version = (& $py -c "import sys;print('%d.%d' % sys.version_info[:2])").Trim()
if ([version]$version -lt [version]'3.10') { throw "Python $version est trop ancien (3.10 minimum)." }
Ok "Python $version : $py"

# ── 2. Copie du programme ─────────────────────────────────────────
Titre "Copie du programme"
New-Item -ItemType Directory -Force $Prog | Out-Null
$AncienProg = Join-Path $env:LOCALAPPDATA 'EnvoyerObsidian'          # nom de la version 0.1 avant renommage
if ((Test-Path (Join-Path $AncienProg 'config.json')) -and -not (Test-Path (Join-Path $Prog 'config.json'))) {
    Copy-Item (Join-Path $AncienProg 'config.json') $Prog
    if (Test-Path (Join-Path $AncienProg 'tessdata')) { Copy-Item -Recurse (Join-Path $AncienProg 'tessdata') $Prog }
    Info "Configuration reprise de l'ancienne installation ($AncienProg) ; ce dossier peut ensuite être supprimé."
}
foreach ($d in @('programme', 'extension', 'docs')) {
    $cible = Join-Path $Prog $d
    if (Test-Path $cible) { Remove-Item -Recurse -Force $cible }
    Copy-Item -Recurse (Join-Path $Source $d) $cible
}
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $Prog 'extension\icones\cle.json')
Ok "Programme copié dans $Prog"

# ── 3. Modules Python du convertisseur ────────────────────────────
Titre "Modules Python"
Info "Installation (quelques minutes la première fois)…"
& $py -m pip install --user --upgrade --quiet --disable-pip-version-check pymupdf python-pptx imagehash opencv-python-headless pytesseract jsonschema pyyaml lxml pillow numpy
if ($LASTEXITCODE -ne 0) { Alerte "pip a signalé une erreur : la conversion peut échouer sur certains documents." } else { Ok "Modules installés" }

# ── 4. Tesseract (OCR des scans) ──────────────────────────────────
Titre "Tesseract (lecture des pages scannées)"
$tessExe = @("$env:ProgramFiles\Tesseract-OCR\tesseract.exe", "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $tessExe -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    if (Demander "Tesseract est absent. L'installer avec winget ?") {
        winget install -e --id UB-Mannheim.TesseractOCR --accept-source-agreements --accept-package-agreements
        $tessExe = @("$env:ProgramFiles\Tesseract-OCR\tesseract.exe", "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    }
}
$tessDossier = $null; $tessdata = Join-Path $Prog 'tessdata'
if ($tessExe) {
    $tessDossier = Split-Path $tessExe
    Ok "Tesseract : $tessExe"
    New-Item -ItemType Directory -Force $tessdata | Out-Null
    foreach ($l in @('eng', 'osd')) {
        $f = Join-Path $tessDossier "tessdata\$l.traineddata"
        if ((Test-Path $f) -and -not (Test-Path (Join-Path $tessdata "$l.traineddata"))) { Copy-Item $f $tessdata }
    }
    foreach ($l in @('fra', 'eng')) {
        $dest = Join-Path $tessdata "$l.traineddata"
        if (-not (Test-Path $dest)) {
            Info "Téléchargement de la langue $l (github.com/tesseract-ocr/tessdata_fast)…"
            try {
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                Invoke-WebRequest -UseBasicParsing "https://github.com/tesseract-ocr/tessdata_fast/raw/main/$l.traineddata" -OutFile $dest
            } catch { Alerte "Langue $l non téléchargée : $($_.Exception.Message)" }
        }
    }
    Ok "Langues OCR : $((Get-ChildItem $tessdata -Filter *.traineddata | ForEach-Object { $_.BaseName }) -join ', ')"
} else {
    Alerte "Sans Tesseract, les PDF scannés ne seront pas convertis correctement (les PDF natifs et les pages web fonctionnent)."
}

# ── 5. LibreOffice (PowerPoint seulement) ─────────────────────────
Titre "LibreOffice (seulement pour convertir des fichiers PowerPoint)"
if (Test-Path "$env:ProgramFiles\LibreOffice\program\soffice.exe") { Ok "LibreOffice présent" }
elseif ((Get-Command winget -ErrorAction SilentlyContinue) -and (Demander "LibreOffice est absent. L'installer (gros téléchargement) ?" $false)) {
    winget install -e --id TheDocumentFoundation.LibreOffice --accept-source-agreements --accept-package-agreements
} else { Info "Ignoré : les PowerPoint ne pourront pas être convertis." }

# ── 6. Git (shell utilisé par Claude Code) ────────────────────────
Titre "Git pour Windows (shell de Claude Code)"
if (Get-Command git -ErrorAction SilentlyContinue) { Ok "Git présent" }
elseif ((Get-Command winget -ErrorAction SilentlyContinue) -and (Demander "Git est absent ; Claude Code l'utilise pour lancer les scripts. L'installer ?")) {
    winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements
} else { Alerte "Sans Git, Claude Code utilisera PowerShell s'il le peut." }

# ── 7. Claude Code (ligne de commande) ────────────────────────────
Titre "Claude Code (ligne de commande)"
function Trouver-Claude {
    $c = Get-Command claude -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    foreach ($p in @("$env:USERPROFILE\.local\bin\claude.exe", "$env:APPDATA\npm\claude.cmd")) { if (Test-Path $p) { return $p } }
    return $null
}
$claude = Trouver-Claude
if (-not $claude) {
    if (Demander "Claude Code (ligne de commande) est absent. L'installer avec l'installateur officiel d'Anthropic ?") {
        Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
        $claude = Trouver-Claude
    }
}
if (-not $claude) { throw "Claude Code est introuvable. Installez-le (https://claude.ai/install.ps1), puis relancez cet installateur." }
Ok "Claude Code : $claude"
if (Demander "Faut-il connecter Claude Code à votre compte (première utilisation) ? Une fenêtre s'ouvrira : connectez-vous, puis tapez /exit." $false) {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', "& '$claude'" -Wait
}

# ── 8. Vault Obsidian ─────────────────────────────────────────────
Titre "Vault Obsidian"
$configPath = Join-Path $Prog 'config.json'
$ancien = $null
if (Test-Path $configPath) { $ancien = Get-Content $configPath -Raw -Encoding UTF8 | ConvertFrom-Json }
$vaults = @()
$obsJson = Join-Path $env:APPDATA 'obsidian\obsidian.json'
if (Test-Path $obsJson) {
    $obs = Get-Content $obsJson -Raw -Encoding UTF8 | ConvertFrom-Json
    $vaults = @($obs.vaults.PSObject.Properties | ForEach-Object { $_.Value.path } | Where-Object { Test-Path $_ })
}
$vault = $null
if ($ancien -and $ancien.vault -and (Test-Path $ancien.vault)) {
    if (Demander "Garder le vault $($ancien.vault) ?") { $vault = $ancien.vault }
}
if (-not $vault) {
    if ($vaults.Count -eq 1) {
        if (Demander "Utiliser le vault $($vaults[0]) ?") { $vault = $vaults[0] }
    } elseif ($vaults.Count -gt 1) {
        for ($i = 0; $i -lt $vaults.Count; $i++) { Write-Host "    [$($i + 1)] $($vaults[$i])" }
        $n = Read-Host "  ?   Numéro du vault"
        $vault = $vaults[[int]$n - 1]
    }
}
if (-not $vault) { $vault = Read-Host "  ?   Chemin complet du vault Obsidian" }
if (-not (Test-Path $vault)) { throw "Vault introuvable : $vault" }
Ok "Vault : $vault"

# ── 8 bis. Plugin tiers Ingot (lecture des classeurs Excel dans Obsidian) ──
$ingotSource = Join-Path $Source 'tiers\ingot'
if ((Test-Path (Join-Path $ingotSource 'main.js')) -and (Demander "Installer le plugin Ingot (ouvre les Excel dans Obsidian) dans ce vault ?")) {
    $ingotCible = Join-Path $vault '.obsidian\plugins\ingot'
    New-Item -ItemType Directory -Force -Path $ingotCible | Out-Null
    foreach ($f in @('main.js', 'manifest.json', 'styles.css')) { Copy-Item -Force (Join-Path $ingotSource $f) $ingotCible }
    $actifsPath = Join-Path $vault '.obsidian\community-plugins.json'
    $actifs = @()
    if (Test-Path $actifsPath) { $actifs = @(Get-Content $actifsPath -Raw -Encoding UTF8 | ConvertFrom-Json) }
    if ($actifs -notcontains 'ingot') {
        $actifs += 'ingot'
        Ecrire $actifsPath (ConvertTo-Json -InputObject @($actifs))
    }
    Ok "Ingot installé (redémarrer Obsidian pour le charger)"
}

# ── 9. Configuration ──────────────────────────────────────────────
Titre "Configuration"
$docs = [Environment]::GetFolderPath('MyDocuments')
$config = [ordered]@{
    vault             = $vault
    dossier_depot     = 'SmartExplorer'
    exclusions_cours  = @('PASS', '(Pièces Jointes)', 'VAULT CONCEPTS', '_MagnaTabula_test')
    arrivee           = (Join-Path $docs 'Obsidian-Arrivée')
    claude            = $claude
    python            = $py
    skill             = (Join-Path $Prog 'programme\skill')
    tesseract_dossier = $tessDossier
    tessdata          = $tessdata
    modele            = ''
    modele_resume     = 'opus'
    facturation       = 'abonnement'
}
if ($ancien) {
    foreach ($k in @('dossier_depot', 'exclusions_cours', 'arrivee', 'modele', 'modele_resume', 'facturation')) { if ($null -ne $ancien.$k) { $config[$k] = $ancien.$k } }
}
if ([Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')) {
    $choix = Demander "Une clé API Anthropic est enregistrée. Facturer les conversions sur la clé API (sinon : abonnement Claude) ?" ($config.facturation -eq 'api')
    if ($choix) { $config.facturation = 'api' } else { $config.facturation = 'abonnement' }
}
Info "Facturation des conversions : $($config.facturation)  (modifiable avec programme\saisir_cle_api.ps1)"
Ecrire $configPath ($config | ConvertTo-Json -Depth 4)
New-Item -ItemType Directory -Force $config.arrivee | Out-Null
Ok "config.json écrit ; dossier d'arrivée : $($config.arrivee)"

# ── 10. Relais (native messaging) ─────────────────────────────────
Titre "Liaison Brave ↔ relais"
$cmd = Join-Path $Prog 'programme\relais.cmd'
Ecrire $cmd ("@echo off`r`n`"$py`" -u `"%~dp0relais.py`" %*`r`n")
$manifeste = Join-Path $Prog 'programme\relais_manifeste.json'
$m = [ordered]@{ name = $HostName; description = 'Relais SmartExplorerOBS'; path = $cmd; type = 'stdio'; allowed_origins = @("chrome-extension://$ExtId/") }
Ecrire $manifeste ($m | ConvertTo-Json -Depth 3)
foreach ($base in @('HKCU:\Software\BraveSoftware\Brave-Browser\NativeMessagingHosts', 'HKCU:\Software\Google\Chrome\NativeMessagingHosts')) {
    $cle = "$base\$HostName"
    New-Item -Path $cle -Force | Out-Null
    Set-Item -Path $cle -Value $manifeste
}
Ok "Relais déclaré pour Brave (et Chrome)"

$test = & $py (Join-Path $Prog 'programme\relais.py') --test
try {
    $t = $test | ConvertFrom-Json
    if ($t.vault_ok) { Ok "Relais testé : $($t.cours.Count) cours trouvés ($($t.cours -join ' · '))" } else { Alerte "Relais lancé, mais le vault est introuvable." }
} catch { Alerte "Le test du relais a échoué : $test" }

# ── 11. Brave ─────────────────────────────────────────────────────
Titre "Dernière étape, dans Brave (une seule fois)"
$extDir = Join-Path $Prog 'extension'
Set-Clipboard -Value $extDir
Write-Host "  1. Ouvrez  brave://extensions  dans la barre d'adresse."
Write-Host "  2. Activez « Mode développeur » (en haut à droite)."
Write-Host "  3. Cliquez « Charger l'extension non empaquetée » et choisissez :"
Write-Host "       $extDir" -ForegroundColor Cyan
Write-Host "     (ce chemin est déjà copié : collez-le avec Ctrl+V dans la fenêtre de choix)"
Write-Host "  4. Cliquez sur la pièce de puzzle, puis sur l'épingle à côté de « SmartExplorerOBS »."
Write-Host "  5. Pour les PDF ouverts depuis votre disque : dans les détails de l'extension, activez « Autoriser l'accès aux URL de fichier »."
Write-Host ""
Write-Host "Installation terminée." -ForegroundColor Green
