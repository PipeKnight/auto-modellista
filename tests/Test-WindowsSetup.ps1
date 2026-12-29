# The Windows setup, closed in the middle on a real Windows and started again. The programs are the finished EXE files, as a player starts them, with
# the build tools and the shell that they fetch themselves. The disc is a made-up one (tests/synthetic_disc.py), so there is no game data.
# Needs a connection to GitHub. Run by .github/workflows/windows-setup.yml. The way to end a whole process tree at once comes from my
# Tokyo Xtreme Racer Drift 2 port (scripts/Test-WindowsSetup.ps1, 3fb3641).
param(
    [Parameter(Mandatory = $true)][string]$Exe,    # the version whose setup is closed
    [Parameter(Mandatory = $true)][string]$Disc,
    [Parameter(Mandatory = $true)][string]$Work,   # a new folder with a short path
    [string]$Update,                               # a newer EXE, for the player who is stuck; without it every next start has to work
    [switch]$Launcher                              # as RecompLauncher starts it, and look at the progress it shows
)
$ErrorActionPreference = 'Stop'
$Exe = (Resolve-Path -LiteralPath $Exe).Path
$Disc = (Resolve-Path -LiteralPath $Disc).Path
if ($Update) { $Update = (Resolve-Path -LiteralPath $Update).Path }
$Work = [IO.Directory]::CreateDirectory($Work).FullName
$data = Join-Path $Work 'player data'
$libraries = Join-Path $data 'local\windows\third_party'
$name = if ($Update) { 'published' } else { 'this version' }
$table = New-Object 'System.Collections.Generic.List[string]'
$faults = New-Object 'System.Collections.Generic.List[string]'
function Write-Table {
    $text = @('| Version | Case | Result |', '| --- | --- | --- |') + $table.ToArray()
    [IO.File]::WriteAllLines((Join-Path $Work 'result.md'), [string[]]$text)
    if ($env:GITHUB_STEP_SUMMARY) { [IO.File]::AppendAllText($env:GITHUB_STEP_SUMMARY, ($text -join "`n") + "`n") }
}
trap { Write-Table; break }  # what was found until then is worth reading too
function Note([string]$Version, [string]$Case, [string]$Result) {
    $table.Add("| $Version | $Case | $Result |")
    Write-Host "RESULT  $Version | $Case | $Result"
}

# Ends a program with everything it started, at once: unpacking takes less time than starting taskkill.
Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public sealed class SetupJob : IDisposable {
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr security, string name);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateJobObject(IntPtr job, uint code);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    IntPtr job;
    public SetupJob(IntPtr process) {
        job = CreateJobObject(IntPtr.Zero, null);
        if (job == IntPtr.Zero || !AssignProcessToJobObject(job, process)) throw new Win32Exception();
    }
    public void End() { if (!TerminateJobObject(job, 9)) throw new Win32Exception(); }
    public void Dispose() { CloseHandle(job); }
}
'@

# Starts the setup and keeps what it writes. -StopWhen: ends the whole process tree as soon as the condition holds.
function Start-Setup([string]$Program, [scriptblock]$StopWhen) {
    $log = Join-Path $Work ('log-' + [Guid]::NewGuid().ToString('N') + '.txt')
    $line = "set /p go= & `"$Program`" --prepare --disc `"$Disc`" --data-dir `"$data`" > `"$log`" 2>&1 & exit !errorlevel!"
    $start = New-Object Diagnostics.ProcessStartInfo 'cmd.exe', "/v:on /d /s /c `"$line`""
    $start.UseShellExecute = $false
    $start.WorkingDirectory = $Work
    $start.RedirectStandardInput = $true
    if ($Launcher) { $start.EnvironmentVariables['AM_LAUNCHER_DATA'] = $data }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $process = [Diagnostics.Process]::Start($start)
    $job = New-Object SetupJob $process.Handle
    # cmd waits for this line, so everything it starts belongs to the job.
    $process.StandardInput.WriteLine('go')
    $process.StandardInput.Close()
    $stopped = $false
    while (!$process.HasExited) {
        if ($StopWhen -and (& $StopWhen)) { $job.End(); $stopped = $true; break }
        if (!$StopWhen) { [void]$process.WaitForExit(200) }
    }
    $process.WaitForExit()
    $job.Dispose()
    if ($stopped) { Start-Sleep -Milliseconds 500 }
    $text = ''
    foreach ($file in $log, (Join-Path $data 'launcher.log')) {
        if (![IO.File]::Exists($file)) { continue }
        $reader = New-Object IO.StreamReader (New-Object IO.FileStream $file, 'Open', 'Read', 'ReadWrite, Delete')
        try { $text += $reader.ReadToEnd() } finally { $reader.Dispose() }
    }
    return [pscustomobject]@{ Code = $process.ExitCode; Stopped = $stopped; Text = $text; Seconds = [int]$clock.Elapsed.TotalSeconds }
}
function Remove-Folder([string]$Folder) {
    for ($try = 1; [IO.Directory]::Exists($Folder); $try++) {
        # A virus scanner can hold new files for a moment.
        try { [IO.Directory]::Delete($Folder, $true) } catch { if ($try -ge 50) { throw }; Start-Sleep -Milliseconds 100 }
    }
}
function Get-Libraries {
    @(foreach ($folder in 'wgpu-native', 'sdl2', 'dxc') {
        $folder = Join-Path $libraries $folder
        if ([IO.Directory]::Exists($folder)) {
            foreach ($file in [IO.Directory]::GetFiles($folder, '*', 'AllDirectories')) { "$($file.Substring($libraries.Length)) $((Get-FileHash -LiteralPath $file).Hash)" }
        }
    }) | Sort-Object
}
# How many files are missing, too many or different.
function Get-Differences {
    $left = New-Object 'System.Collections.Generic.HashSet[string]' (,[string[]]$whole)
    $left.SymmetricExceptWith([string[]]@(Get-Libraries))
    return $left.Count
}
# The finished runner is deleted before every start, so that the setup has to link it with the libraries it finds.
function Remove-Runner {
    foreach ($file in [IO.Directory]::GetFiles((Join-Path $data 'local\windows'), 'ps2run.exe', 'AllDirectories')) { [IO.File]::Delete($file) }
}
function Test-NextStart([string]$Version, [string]$Case, [string]$Program, [bool]$MustWork) {
    Remove-Runner
    $next = Start-Setup $Program $null
    $difference = Get-Differences
    $line = @($next.Text -split "`r?`n" | Where-Object { $_ -match '(?i)\berror\b|truncated|malformed' })[0]
    Note $Version $Case ("next start: exit code $($next.Code), " + $(if ($difference) { "$difference differences in the libraries" } else { 'libraries complete' }) +
                         $(if ($next.Code -and $line) { ", $($line.Trim())" }))
    if ($MustWork -and ($next.Code -or $difference)) {
        Write-Host $next.Text
        $faults.Add("$Version, $Case")
    }
}

$clean = Start-Setup $Exe $null
if ($clean.Code) { Write-Host $clean.Text; throw 'The undisturbed setup failed.' }
$whole = @(Get-Libraries)
Note $name 'first setup, not disturbed' "$($clean.Seconds) s on this computer, $($whole.Count) files in the libraries"
if ($Launcher) {
    $seen = @([regex]::Matches($clean.Text, '(?m)^progress (\d\.\d+) (.+?)\r?$'))
    # The program passes the lines on, and its log holds them once more.
    $seen = @($seen | Select-Object -First ($seen.Count / 2))
    $parts = @($seen | ForEach-Object { [double]::Parse($_.Groups[1].Value, [Globalization.CultureInfo]::InvariantCulture) })
    $back = @(1..($parts.Count - 1) | Where-Object { $parts[$_] -lt $parts[$_ - 1] }).Count
    $kinds = @($seen | ForEach-Object { $_.Groups[2].Value -replace ',? (step )?\d+( of \d+)?( MB)?', '' } | Select-Object -Unique)
    Note $name 'progress lines' "$($parts.Count) lines from $($parts[0]) to $($parts[-1]), $back steps back: $($kinds -join '; ')"
    if ($back -or $parts[-1] -ne 1 -or !($clean.Text -match 'progress 0\.0\d+ Downloading the build tools, \d+ of \d+ MB') -or
        $kinds -notcontains 'Compiling the game') { $faults.Add('progress lines') }
}

$cases = @(
    @('closed while loading wgpu-native', 'wgpu-native\wgpu.zip', 1MB),
    @('closed while unpacking wgpu-native', 'wgpu-native\lib\libwgpu_native.a', 1MB),
    @('closed while loading SDL2', 'sdl2\sdl2.zip', 1MB),
    @('closed while unpacking SDL2', 'sdl2\SDL2-2.32.10\x86_64-w64-mingw32\lib\libSDL2.a', 100KB),
    @('closed while copying SDL2', 'sdl2\lib\libSDL2.a', 1),
    @('closed while loading DXC', 'dxc\dxc.zip', 1MB),
    @('closed while unpacking DXC', 'dxc\unpacked\bin\x64\dxcompiler.dll', 1MB),
    @('closed while copying DXC', 'dxc\dxcompiler.dll', 1)
)
function Stop-Inside([object[]]$Case) {
    # A fast computer unpacks in well under a second, so a try can come too late.
    for ($try = 1; $try -le 4; $try++) {
        $folder, $rest = $Case[1] -split '\\', 2
        # The other two libraries stay, so that the setup comes to this one at once.
        foreach ($old in [IO.Directory]::GetDirectories($libraries, "*$folder*")) { Remove-Folder $old }
        $size = $Case[2]
        $private = !$Update
        $root = $libraries
        $condition = {
            $places = if ($private) { [IO.Directory]::GetDirectories($root, ".$folder-new-*") } else { ,(Join-Path $root $folder) }
            foreach ($place in $places) {
                $info = New-Object IO.FileInfo (Join-Path $place $rest)
                if ($info.Exists -and $info.Length -ge $size) { return $true }
            }
            return $false
        }.GetNewClosure()
        $run = Start-Setup $Exe $condition
        if ($run.Stopped -and (Get-Differences)) { return $true }
    }
    return $false
}
foreach ($case in $cases) {
    if (!(Stop-Inside $case)) { Note $name $case[0] 'not caught in four tries'; continue }
    Test-NextStart $name $case[0] $Exe (!$Update)
    if ($Update -and $case[0] -match 'unpacking wgpu|copying') {
        # The folder is as the old version left it after its failed start.
        if ($case[0] -match 'wgpu') { Test-NextStart $name "$($case[0]), started once more" $Exe $false }
        Test-NextStart 'this version' "update after: $($case[0])" $Update $true
    }
}
Write-Table
if ($faults.Count) { throw "FAILED: $($faults -join '; ')" }
Write-Host 'PASSED'
