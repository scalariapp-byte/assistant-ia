# Installe Assistant IA et les logiciels dont il a besoin (via winget, l'installateur de Windows).
#   Clic droit > Exécuter avec PowerShell, ou :  powershell -ExecutionPolicy Bypass -File installer.ps1 [-Tout]
#   -Tout : ajoute aussi Ollama (IA locales), les outils Android (téléphone) et Blender (3D).
param([switch]$Tout)
$ErrorActionPreference = 'Stop'
$ici = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Write-Host "winget est introuvable : installe « App Installer » depuis le Microsoft Store, puis relance." -ForegroundColor Red; exit 1 }

$logiciels = [ordered]@{
  'Python.Python.3.12'   = 'Python 3.12'
  'Git.Git'              = 'Git'
  'GitHub.cli'           = 'GitHub CLI'
  'Google.Chrome'        = 'Google Chrome'
  'OpenJS.NodeJS.LTS'    = 'Node.js'
  'Anthropic.ClaudeCode' = 'Claude Code'
}
if ($Tout) { $logiciels['Ollama.Ollama'] = 'Ollama (IA locales)'; $logiciels['Google.PlatformTools'] = 'Outils Android (adb)'; $logiciels['BlenderFoundation.Blender'] = 'Blender' }

foreach ($id in $logiciels.Keys) {
  Write-Host "-> $($logiciels[$id])" -ForegroundColor Cyan
  winget list --id $id --exact --accept-source-agreements | Out-Null
  if ($LASTEXITCODE -eq 0) { Write-Host "   déjà installé"; continue }
  winget install --id $id --exact --silent --accept-package-agreements --accept-source-agreements
}

# Python vient peut-être d'être installé : on recharge le PATH de cette fenêtre
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
Write-Host "-> Modules Python" -ForegroundColor Cyan
py -m pip install --upgrade --quiet -r (Join-Path $ici 'requirements.txt')

# Raccourci sur le Bureau et dans le menu Démarrer
$pyw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $pyw) { $pyw = Join-Path (Split-Path (py -c "import sys;print(sys.executable)")) 'pythonw.exe' }
$sh = New-Object -ComObject WScript.Shell
foreach ($d in @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))) {
  $l = $sh.CreateShortcut((Join-Path $d 'Assistant IA.lnk'))
  $l.TargetPath = $pyw; $l.Arguments = '"' + (Join-Path $ici 'lancer.py') + '"'; $l.WorkingDirectory = $ici; $l.IconLocation = (Join-Path $ici 'assistant.ico'); $l.Save()
}
Write-Host "`nC'est prêt : ouvre « Assistant IA » depuis le Bureau." -ForegroundColor Green
Write-Host "Première fois : connecte Claude Code (commande « claude » dans un terminal), puis GitHub avec le bouton en haut de l'app."
