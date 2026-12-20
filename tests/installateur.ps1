# Installateur Windows : installation, mise à jour par-dessus une ancienne version (aussi quand elle tourne), désinstallation.
# À lancer sur une machine jetable (CI) : il installe et désinstalle pour de vrai.
#   pwsh tests/installateur.ps1 <nouvel installateur> <ancien installateur> <dossier attendu>
param([string]$Nouveau, [string]$Ancien, [string]$Attendu)
$ErrorActionPreference = 'Stop'
$App = Join-Path $env:LOCALAPPDATA 'Programs\transcription.page'
$Exe = Join-Path $App 'transcription-page.exe'
$Menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\transcription.page\transcription.page.lnk'
$Journal = Join-Path $env:TEMP 'installation.log'
if (Test-Path $App) { throw "Déjà installée ici : essai refusé." }
$Echecs = @()

function Installer([string]$f) {
    $p = Start-Process $f -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$Journal" -PassThru
    $null = $p.Handle      # sans cela, ExitCode reste vide
    if (-not $p.WaitForExit(300000)) { $p.Kill(); throw "Installation bloquée : $f" }
    if ($p.ExitCode) { Get-Content $Journal -Tail 40 | Out-Host; throw "Installation : code $($p.ExitCode) ($f)" }
}

function Fichiers([string]$d) {
    $d = (Resolve-Path $d).Path
    Get-ChildItem $d -Recurse -File | ForEach-Object { $_.FullName.Substring($d.Length + 1) } | Where-Object { $_ -notlike 'unins*' }
}

function Comparer([string]$cas) {
    $e = @(Compare-Object @(Fichiers $Attendu) @(Fichiers $App))
    $trop = @($e | Where-Object SideIndicator -eq '=>')
    $manque = @($e | Where-Object SideIndicator -eq '<=')
    $octets = 0
    foreach ($x in $trop) { $octets += (Get-Item (Join-Path $App $x.InputObject)).Length }
    $meme = (Get-FileHash $Exe).Hash -eq (Get-FileHash (Join-Path $Attendu 'transcription-page.exe')).Hash
    if ($trop.Count -or $manque.Count -or -not $meme) {
        $script:Echecs += $cas
        Write-Host ("ÉCHEC   {0} : {1} fichiers en trop ({2:N0} Mo), {3} manquants, programme à jour : {4}" -f $cas, $trop.Count, ($octets / 1e6), $manque.Count, $meme)
        $trop | Select-Object -First 8 | ForEach-Object { Write-Host "          $($_.InputObject)" }
    } else { Write-Host "ok      $cas" }
}

function Desinstaller {
    $p = Start-Process (Join-Path $App 'unins000.exe') -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -PassThru
    $null = $p.WaitForExit(120000)
    $fin = (Get-Date).AddSeconds(60)      # le désinstallateur se relance depuis un dossier temporaire
    while (((Test-Path $App) -or (Test-Path $Menu)) -and (Get-Date) -lt $fin) { Start-Sleep -Milliseconds 300 }
    if ((Test-Path $App) -or (Test-Path $Menu)) {
        $script:Echecs += 'désinstallation'
        Write-Host 'ÉCHEC   désinstallation, il reste :'
        Get-ChildItem $App -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 8 | ForEach-Object { Write-Host "          $_" }
        Remove-Item $App -Recurse -Force -ErrorAction SilentlyContinue
    } else { Write-Host 'ok      désinstallation' }
}

Installer $Nouveau
Comparer 'installation neuve'
if (-not (Test-Path $Menu)) { $Echecs += 'menu'; Write-Host 'ÉCHEC   pas de raccourci dans le menu Démarrer' }
python "$PSScriptRoot/application.py" $Exe --browser
if ($LASTEXITCODE) { $Echecs += 'application installée' }
Desinstaller

Installer $Ancien
Installer $Nouveau
Comparer 'mise à jour'
python "$PSScriptRoot/application.py" $Exe --browser
if ($LASTEXITCODE) { $Echecs += 'application mise à jour' }
Desinstaller

# L'ancienne version est ouverte pendant la mise à jour
Installer $Ancien
$env:TP_BROWSER = '1'; $env:TP_PORT = '8765'; $env:BROWSER = 'true'
$vieille = Start-Process $Exe -ArgumentList '--browser' -PassThru
$fin = (Get-Date).AddSeconds(90)
while ($true) {
    try { $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:8765/api/health'; break }
    catch { if ((Get-Date) -gt $fin) { throw "L'ancienne version ne démarre pas." }; Start-Sleep -Milliseconds 300 }
}
try { Installer $Nouveau; Comparer 'mise à jour, application ouverte' }
catch { $Echecs += 'application ouverte'; Write-Host "ÉCHEC   mise à jour, application ouverte : $_" }
if (-not $vieille.HasExited) { Stop-Process -Id $vieille.Id -Force; $vieille.WaitForExit() }
Desinstaller

if ($Echecs.Count) { throw "Échecs : $($Echecs -join ', ')" }
