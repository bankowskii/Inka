$ErrorActionPreference = 'Stop'
Write-Host "INKA PvP Sync setup" -ForegroundColor Cyan
$wow = Read-Host "Enter WoW Forever directory (the folder containing WTF and Interface)"
$wow = $wow.Trim('"')
if (!(Test-Path (Join-Path $wow 'WTF'))) { throw 'WTF directory not found' }
if (!(Get-Command python -ErrorAction SilentlyContinue)) { throw 'Install Python 3 first (python.org)' }
if (!(Get-Command gh -ErrorAction SilentlyContinue)) { throw 'Install GitHub CLI first (cli.github.com)' }
& gh auth status
if ($LASTEXITCODE -ne 0) { & gh auth login; if ($LASTEXITCODE -ne 0) { throw 'GitHub authorization failed' } }
$root=Join-Path $env:LOCALAPPDATA 'InkaSync'
New-Item -ItemType Directory -Force $root | Out-Null
$base='https://raw.githubusercontent.com/bankowskii/Inka/main/'
$addon=Join-Path $wow 'Interface\AddOns\InkaSync'
New-Item -ItemType Directory -Force $addon | Out-Null
foreach ($file in @('InkaSync.toc','InkaSync.lua')) {
 Invoke-WebRequest -UseBasicParsing -Uri ($base+'addon/InkaSync/'+$file) -OutFile (Join-Path $addon $file)
}
$script=Join-Path $root 'sync.py'
Invoke-WebRequest -UseBasicParsing -Uri ($base+'addon/sync.py') -OutFile $script
$wtf=Join-Path $wow 'WTF'
$python=(Get-Command python).Source
$startup=[Environment]::GetFolderPath('Startup')
$shortcut=Join-Path $startup 'INKA PvP Sync.lnk'
$opt=Read-Host 'Start automatically with Windows? (y/n)'
if ($opt -eq 'y') {
 $ws=New-Object -ComObject WScript.Shell
 $lnk=$ws.CreateShortcut($shortcut)
 $lnk.TargetPath=$python
 $lnk.Arguments='"'+$script+'" "'+$wtf+'"'
 $lnk.WorkingDirectory=$root
 $lnk.Save()
}
Start-Process -FilePath $python -ArgumentList ('"'+$script+'" "'+$wtf+'"') -WorkingDirectory $root
Write-Host "Installed. Restart WoW. Open your bank, then /reload to save data." -ForegroundColor Green
