param(
    [Parameter(Position=0)][string]$Iso,
    [switch]$Check,
    [switch]$Racing,
    [switch]$Wheel,
    [string]$WheelFfb,
    [switch]$WheelInvert,
    [switch]$Pal480p,
    [switch]$Ally,
    [switch]$Mouse,
    [switch]$Fullscreen,
    [switch]$Windowed,
    [switch]$Prepare,
    [switch]$Inspect,
    [switch]$Headless,
    [int]$FrameLimit = 0,
    [ValidateSet('auto','1','2','3','4')][string]$Scale,
    [switch]$LowSpec,
    [string]$Aspect,
    [string]$Tools
)
$ErrorActionPreference = 'Stop'
# Windows PowerShell 5.1 can evaluate parameter defaults before setting PSScriptRoot.
if (!$Tools) { $Tools = Join-Path $PSScriptRoot 'local\portable' }
if ($Fullscreen -and $Windowed) { throw 'Choose either -Fullscreen or -Windowed' }
if ($Headless -and ($Fullscreen -or $Windowed)) { throw 'Choose headless or a window mode' }
if ($Prepare -and $Inspect) { throw 'Choose preparation or inspection' }
if ($FrameLimit -lt 0) { throw 'Invalid frame limit' }
$local = Join-Path $PSScriptRoot 'local\windows'
$last = Join-Path $local 'disc.txt'
if (!$Check -and !$Iso) {
    if (Test-Path -LiteralPath $last) { $Iso = Get-Content -Raw -LiteralPath $last -Encoding UTF8 }
    if (!$Iso -or !(Test-Path -LiteralPath $Iso -PathType Leaf)) {
        Add-Type -AssemblyName System.Windows.Forms
        $picker = New-Object System.Windows.Forms.OpenFileDialog
        $picker.Title = 'Select your Auto Modellista PS2 disc'
        $picker.Filter = 'PS2 disc image (*.iso;*.zip)|*.iso;*.zip'
        if ($picker.ShowDialog() -ne 'OK') { return }
        $Iso = $picker.FileName
    }
}
if (@('env.ps1', 'python\python.exe', 'llvm-mingw\bin\clang++.exe', 'cmake\bin\cmake.exe',
      'ninja\ninja.exe','mingit\usr\bin\bash.exe') | Where-Object { !(Test-Path -LiteralPath (Join-Path $Tools $_)) }) {
    & "$PSScriptRoot\scripts\portable.ps1" -Dir $Tools
    if (!(Test-Path -LiteralPath "$Tools\env.ps1")) { throw 'Portable setup failed' }
}
$original = $env:Path
try {
    $env:Path = "$Tools\llvm-mingw\bin;$Tools\cmake\bin;$Tools\ninja;$Tools\python;$Tools\mingit\usr\bin;$env:SystemRoot\System32"
    $script = Join-Path $PSScriptRoot 'am.py'
    if ($Check) {
        & python $script check
    } else {
        $Iso = (Get-Item -LiteralPath $Iso).FullName
        $action = if ($Inspect) { 'inspect' } elseif ($Prepare) { 'prepare' } else { 'play' }
        $options = @('--remember')
        if ($Racing) { $options += '--racing', '--progressive' }
        if ($Wheel) { $options += '--wheel' }
        if ($WheelFfb) { $options += '--wheel-ffb', $WheelFfb }
        if ($WheelInvert) { $options += '--wheel-invert' }
        if ($Pal480p) { $options += '--pal-480p' }
        if ($Ally) { $options += '--ally' }
        if ($Mouse) { $options += '--mouse' }
        if ($Fullscreen) { $options += '--fullscreen' }
        if ($Windowed) { $options += '--windowed' }
        if ($Headless) { $options += '--headless' }
        if ($Scale) { $options += '--scale', $Scale.ToLowerInvariant() }
        if ($LowSpec) { $options += '--low-spec' }
        if ($Aspect) { $options += '--aspect', $Aspect }
        if ($FrameLimit) { $options += '--', '--frames', "$FrameLimit" }
        & python $script $action $Iso @options
    }
    if ($LASTEXITCODE) { throw "Auto Modellista exited with code $LASTEXITCODE" }
} finally {
    $env:Path = $original
}
