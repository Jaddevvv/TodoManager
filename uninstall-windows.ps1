# Stops the tray app and removes auto-start. Your login (token_cache.json) and the folder stay.
#   powershell -ExecutionPolicy Bypass -File .\uninstall-windows.ps1
$Dir = $PSScriptRoot
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like "*$Dir*tray.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "TODO Manager.lnk") -ErrorAction SilentlyContinue
Write-Host "Uninstalled. Delete this folder too if you want everything gone."
