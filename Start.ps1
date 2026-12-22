param(
    [Parameter(Position=0)][string]$Iso,
    [switch]$Check,
    [switch]$Racing,
    [switch]$Pal480p,
    [switch]$Ally,
    [switch]$Mouse,
    [switch]$Fullscreen,
    [switch]$Windowed,
    [string]$Tools = (Join-Path $PSScriptRoot 'local\portable')
)
$ErrorActionPreference = 'Stop'
if ($Fullscreen -and $Windowed) { throw 'Choose either -Fullscreen or -Windowed' }
$local = Join-Path $PSScriptRoot 'local\windows'
$last = Join-Path $local 'disc.txt'
if (!$Check -and !$Iso) {
    if (Test-Path -LiteralPath $last) { $Iso = Get-Content -Raw -LiteralPath $last -Encoding UTF8 }
    if (!$Iso -or !(Test-Path -LiteralPath $Iso -PathType Leaf)) {
        Add-Type -AssemblyName System.Windows.Forms
        $picker = New-Object System.Windows.Forms.OpenFileDialog
        $picker.Title = 'Select your Auto Modellista PS2 disc'
        $picker.Filter = 'PS2 disc image (*.iso)|*.iso'
        if ($picker.ShowDialog() -ne 'OK') { return }
        $Iso = $picker.FileName
    }
}
if (!(Test-Path -LiteralPath "$Tools\env.ps1")) {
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
        & python $script inspect $Iso
        if ($LASTEXITCODE) { throw 'Disc inspection failed' }
        [IO.Directory]::CreateDirectory($local) | Out-Null
        [IO.File]::WriteAllText($last, $Iso)
        $options = @()
        if ($Racing) { $options += '--racing', '--progressive' }
        if ($Pal480p) { $options += '--pal-480p' }
        if ($Ally) { $options += '--ally' }
        if ($Mouse) { $options += '--mouse' }
        if ($Fullscreen) { $options += '--fullscreen' }
        if ($Windowed) { $options += '--windowed' }
        & python $script play $Iso @options
    }
    if ($LASTEXITCODE) { throw "Auto Modellista exited with code $LASTEXITCODE" }
} finally {
    $env:Path = $original
}
