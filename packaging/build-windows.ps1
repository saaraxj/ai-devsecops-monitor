param([switch]$SkipTests, [switch]$SkipSmoke, [string]$PythonExe = "")
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repo = Split-Path -Parent $PSScriptRoot
Push-Location $repo
try {
    if ($env:OS -ne "Windows_NT") { throw "Build AppMonitor.exe on Windows x64." }
    function Invoke-Checked {
        param([string]$Program, [string[]]$Arguments)
        & $Program @Arguments
        if ($LASTEXITCODE -ne 0) { throw "Build step failed: $Program (exit $LASTEXITCODE)" }
    }
    if (-not $PythonExe) {
        $PythonExe = (& py -3.12 -c "import sys; print(sys.executable)").Trim()
        if ($LASTEXITCODE -ne 0) { throw "Install Python 3.12 x64 or pass -PythonExe." }
    }
    Invoke-Checked $PythonExe @("-c", "import struct,platform,sys; assert sys.version_info[:2] == (3,12) and platform.system() == 'Windows' and struct.calcsize('P') == 8 and platform.machine().upper() in ('AMD64','X86_64')")
    Invoke-Checked $PythonExe @("-m", "venv", "--clear", ".build-venv")
    $python = Join-Path $repo ".build-venv\Scripts\python.exe"
    Invoke-Checked $python @("-m", "pip", "install", "pip==25.3")
    Invoke-Checked $python @("-m", "pip", "install", "-r", "backend/requirements-packaging.txt")
    Invoke-Checked $python @("-m", "pip", "check")
    Push-Location frontend
    $frontendVariables = @{}
    try {
        # Neither local .env files nor inherited VITE_* values belong in the binary.
        Get-ChildItem Env: | Where-Object { $_.Name -like 'VITE_*' } | ForEach-Object {
            $frontendVariables[$_.Name] = $_.Value
            [Environment]::SetEnvironmentVariable($_.Name, $null, 'Process')
        }
        Invoke-Checked "node" @("-e", "const [a,b]=process.versions.node.split('.').map(Number);if(a<22||(a===22&&b<12))process.exit(1)")
        Invoke-Checked "npm.cmd" @("ci")
        Invoke-Checked "npm.cmd" @("run", "build", "--", "--config", "vite.packaging.config.ts")
        if (-not $SkipTests) { Invoke-Checked "npm.cmd" @("test") }
    } finally {
        foreach ($entry in $frontendVariables.GetEnumerator()) {
            [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process')
        }
        Pop-Location
    }
    if (-not $SkipTests) {
        Push-Location backend
        try { Invoke-Checked $python @("-m", "pytest", "-q") }
        finally { Pop-Location }
    }
    # No .env, local databases, models or personal files are Analysis inputs.
    Invoke-Checked $python @("-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", "dist/windows", "--workpath", "build/windows", "packaging/AppMonitor.spec")
    if (-not $SkipSmoke) {
        Invoke-Checked $python @("packaging/smoke.py", "--executable", "dist/windows/AppMonitor.exe")
    }
    Invoke-Checked $python @("packaging/manifest.py", "dist/windows/AppMonitor.exe")
    Write-Host "Executable: $repo\dist\windows\AppMonitor.exe"
    Write-Host "No GitHub Release was created. The build is unsigned."
} finally { Pop-Location }
