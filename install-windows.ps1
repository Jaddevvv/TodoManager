# Installs the To Do tray app on Windows: Python env, Microsoft login, auto-start at login.
# Run from the repo folder (safe to run again after an update):
#   powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
$ErrorActionPreference = "Continue"   # native tools write warnings to stderr: check exit codes instead
$Dir = $PSScriptRoot
# Startup = auto-start at login. Programs = Start Menu, to reopen the app after a Quit.
$Shortcuts = @("Startup", "Programs") | ForEach-Object { Join-Path ([Environment]::GetFolderPath($_)) "TODO Manager.lnk" }

# 1. Python 3.10+  (py launcher first, then python on PATH)
$Py = $null; $PyArgs = @()
foreach ($c in @(@{Exe = "py"; Args = @("-3")}, @{Exe = "python"; Args = @()})) {
    if (-not (Get-Command $c.Exe -ErrorAction SilentlyContinue)) { continue }
    $a = $c.Args
    try { & $c.Exe @a -c "import sys; sys.exit(sys.version_info < (3, 10))" 2>$null } catch { continue }
    if ($LASTEXITCODE -eq 0) { $Py = $c.Exe; $PyArgs = $a; break }
}
if (-not $Py) { Write-Host "Python 3.10+ needed. Install it with:  winget install Python.Python.3.12"; exit 1 }
Write-Host "1/4 Python: $Py $PyArgs"

# 2. Virtual env + packages
$VPy = Join-Path $Dir ".venv\Scripts\python.exe"
$VPyw = Join-Path $Dir ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $VPy)) { & $Py @PyArgs -m venv (Join-Path $Dir ".venv") }
& $VPy -m pip install -q --upgrade pip
& $VPy -m pip install -q -r (Join-Path $Dir "requirements.txt")
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed."; exit 1 }
Write-Host "2/4 Packages installed"

# 3. Microsoft login (browser opens the first time only)
$EnvFile = Join-Path $Dir ".env"
if (-not (Test-Path $EnvFile)) { Copy-Item (Join-Path $Dir ".env.example") $EnvFile }
Write-Host "3/4 Signing in to Microsoft To Do (a browser may open)..."
Push-Location $Dir; & $VPy todo.py; Pop-Location

# 4. Start at login + now
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like "*$Dir*tray.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
foreach ($Shortcut in $Shortcuts) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($Shortcut)
    $s.TargetPath = $VPyw
    $s.Arguments = "`"$(Join-Path $Dir 'tray.py')`""
    $s.WorkingDirectory = $Dir
    $s.Description = "TODO Manager for Microsoft To Do"
    $s.IconLocation = Join-Path $Dir "assets\icon.ico"
    $s.Save()
}
Start-Process -FilePath $VPyw -ArgumentList "`"$(Join-Path $Dir 'tray.py')`"" -WorkingDirectory $Dir
Write-Host "4/4 Running. Look for the badge in your system tray (click ^ if it's hidden). Quit it? Reopen TODO Manager from the Start Menu."
