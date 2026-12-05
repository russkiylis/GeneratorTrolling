# Windows PowerShell 5.1. The official full CPython archive includes venv and ensurepip.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'

$version = '3.13.17'
# https://www.python.org/ftp/python/3.13.17/windows-3.13.17.json (pythoncore, ordinary builds)
$archives = @{
    AMD64 = @('windows-x64', 'win-amd64', 'b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f')
    ARM64 = @('windows-arm64', 'win-arm64', '43b2c7f1c74bdbe4523e93ff9107d5a4506fb89c9440407323ba39e437ae459f')
    x86   = @('windows-x86', 'win32', 'e1c2384cb7103639f74a04ded039399351ae1a94287511cb9e7dd7ddc9b86b93')
}

function Find-UsablePython([string]$exe, [string[]]$prefix = @()) {
    if (-not $exe -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) { return }
    $test = "import sys, sysconfig, ssl, venv, ensurepip; sys.exit(1) if not (sys.version_info[:2] == (3, 13) and sysconfig.get_platform().lower() == '$expectedPlatform' and sys.implementation.name == 'cpython' and not sysconfig.get_config_var('Py_GIL_DISABLED')) else print(sys.executable)"
    # A launcher for a missing interpreter may emit native stderr in Windows PowerShell 5.
    $ErrorActionPreference = 'Continue'
    $reported = & $exe @prefix -I -X utf8 -c $test 2>$null
    if ($LASTEXITCODE -eq 0 -and $reported -and (Test-Path -LiteralPath "$reported" -PathType Leaf)) {
        return "$reported"
    }
}

function Install-Runtime([string]$target, [string]$zip, [string]$expected) {
    if (-not (Test-Path -LiteralPath $zip -PathType Leaf)) {
        throw "Файл Python отсутствует: $zip. Распакуй полный комплект калькулятора."
    }
    Write-Host "Проверяю и распаковываю Python $version из комплекта…"
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne $expected) {
        throw 'Контрольная сумма Python не совпала. Заново распакуй калькулятор из полного ZIP.'
    }
    $parent = Split-Path -Parent $target
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $work = Join-Path $parent ('.setup-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($work) | Out-Null
    try {
        $stage = Join-Path $work 'runtime'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $stage)
        if (-not (Find-UsablePython (Join-Path $stage 'python.exe'))) {
            throw 'Python из комплекта не смог запуститься в этой Windows.'
        }

        if (Test-Path -LiteralPath $target) {
            if (Find-UsablePython (Join-Path $target 'python.exe')) { return }
            # Keep an incomplete previous copy until the bundled runtime has been verified.
            [IO.Directory]::Move($target, (Join-Path $work 'previous'))
        }
        try {
            [IO.Directory]::Move($stage, $target)
        } catch [IO.IOException] {
            # Another launcher may have completed installation concurrently.
            if (-not (Find-UsablePython (Join-Path $target 'python.exe'))) { throw }
        }
    } finally {
        if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    }
}

try {
    $bootstrap = Join-Path $PSScriptRoot 'bootstrap.py'
    if (-not (Test-Path -LiteralPath $bootstrap -PathType Leaf)) {
        throw 'Распакуй ZIP целиком и открой запускалку из папки с bootstrap.py.'
    }
    $arch = $env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }
    # A 64-bit x64 process can also be emulated on an ARM64 host.
    $osEnvironment = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment' -Name PROCESSOR_ARCHITECTURE -ErrorAction SilentlyContinue
    if ($osEnvironment.PROCESSOR_ARCHITECTURE) { $arch = $osEnvironment.PROCESSOR_ARCHITECTURE }
    $archive = $archives[$arch]
    if (-not $archive) { throw "Эта архитектура Windows пока не поддерживается: $arch" }
    $expectedPlatform = $archive[1]
    $data = $env:STASIK_DATA_DIR
    if (-not $data) { $data = Join-Path $env:LOCALAPPDATA 'StasikDestroyer' }
    $runtime = Join-Path $data "runtime\python-$version-$($archive[0])"
    $zip = Join-Path $PSScriptRoot "dependencies\$($archive[0])\python.zip"
    $cached = Join-Path $runtime 'python.exe'
    $python = Find-UsablePython $cached
    if (-not $python) {
        foreach ($name in @('python.exe', 'py.exe', 'python3.exe')) {
            foreach ($cmd in @(Get-Command $name -CommandType Application -All -ErrorAction SilentlyContinue)) {
                # Avoid the Store link that opens a window before the user has agreed.
                if ($cmd.Source -like '*\Microsoft\WindowsApps\*') { continue }
                $prefix = @()
                if ($name -eq 'py.exe') { $prefix = @('-3.13') }
                $python = Find-UsablePython $cmd.Source $prefix
                if ($python) { break }
            }
            if ($python) { break }
        }
    }
    $forward = @($args)
    if (-not $python) {
        if (-not ($forward.Count -gt 0 -and $forward[0] -eq '--install')) {
            Write-Host 'Для калькулятора нужны Python и библиотеки экспорта Word.'
            $answer = Read-Host 'Установить их из комплекта для твоей учётной записи? [д/y — да, Enter — отмена]'
            if ($answer.Trim() -notmatch '^(д|да|y|yes)$') {
                Write-Host 'Установка отменена.'
                exit 0
            }
            $forward = @('--install') + $forward
        }
        Install-Runtime $runtime $zip $archive[2]
        $python = $cached
    }
    & $python $bootstrap @forward
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine("Калькулятор не запустился. $($_.Exception.Message)")
    exit 1
}
