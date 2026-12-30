# A virus scanner can hold the files of a folder for a moment. Windows does not move the folder then.
function Move-ToolFolder([string]$From, [string]$To) {
    for ($try = 1; ; $try++) {
        try { [IO.Directory]::Move($From, $To); return }
        catch [IO.IOException] { if ($try -ge 20) { throw } }
        catch [UnauthorizedAccessException] { if ($try -ge 20) { throw } }
        Start-Sleep -Milliseconds 500
    }
}

# Called under the game's setup lock. Never execute the cached installer or
# environment script on the strength of a ready marker alone.
function Initialize-VerifiedTools {
    param([string]$RootPath, [string]$Installer, [string]$LauncherAssembly,
          [switch]$ReadOnly, [switch]$Direct, [switch]$AutoModellista)

    if (-not ('ToolIntegrity' -as [type])) {
        if ($LauncherAssembly) {
            # As bytes: .NET refuses to load a file by its path when Windows marked it as downloaded from the internet.
            [void][Reflection.Assembly]::Load([IO.File]::ReadAllBytes([IO.Path]::GetFullPath($LauncherAssembly)))
        } else {
            Add-Type -LiteralPath (Join-Path $PSScriptRoot 'windows/ToolIntegrity.cs')
        }
    }
    $RootPath = [IO.Path]::GetFullPath($RootPath)
    [ToolIntegrity]::CheckRoot($RootPath)
    $bootstrap = if ($AutoModellista) { '20feaa08a9ea36d27435024649c14c6f783a72bdbbaf8f526b07116e7cd022ed' }
                 else { 'e7c27f50767b82e80936dd106b282300f69984a8338ca4ad6b69cd7ecafd8100' }
    if (![ToolIntegrity]::TextMatches($Installer, $bootstrap)) {
        throw 'Portable installer integrity check failed. Restore the original launcher support files.'
    }
    $scriptPath = $Installer
    if ($PSVersionTable.PSVersion.Major -le 5) { $scriptPath = [Management.Automation.WildcardPattern]::Escape($Installer) }
    . $scriptPath -Dir $RootPath
    $environmentPath = Join-Path $RootPath 'env.ps1'
    $environmentHash = '7fe744b9659409fe4b8e5ef2cdd6450c40ddf17a6da04c849af23b7181e91d83'
    $environmentOK = $ReadOnly -or [ToolIntegrity]::TextMatches($environmentPath, $environmentHash)
    $pending = @($tools | Where-Object { ![ToolIntegrity]::Matches((Join-Path $RootPath $_.Name), $_.Name) })
    if (!$pending.Count -and $environmentOK) { return }
    # Report the downloads as a whole. Say and ForApp belong to the installer loaded above.
    $ForApp = $true
    $installing = @{ Before = [int64]0; Total = [int64]0; Name = '' }
    foreach ($tool in $pending) { $installing.Total += $tool.Size }
    function Write-Installing([int64]$done, [string]$what) {
        $text = "Downloading the build tools, $([Math]::Floor($done / 1MB)) of $([Math]::Floor($installing.Total / 1MB)) MB$what"
        if ($env:AM_LAUNCHER_DATA) {
            $part = (0.1 * $done / [Math]::Max($installing.Total, 1)).ToString('0.000', [Globalization.CultureInfo]::InvariantCulture)
            $text = "progress $part $text"
        }
        Write-Host $text
    }
    function Say([string]$text) {
        if ($text -match '^@app download (\d+) \d+$') { Write-Installing ($installing.Before + [int64]$Matches[1]) '' }
        elseif ($text -eq '  unpacking') { Write-Installing ($installing.Before + $installing.Size) ". Unpacking $($installing.Name)" }
        elseif ($text -notmatch ' MB \(\d+%\)$') { Write-Host $text }
    }
    # Direct launch may rebuild the generated environment from the pinned script,
    # but must never download or run damaged tools. Custom toolchains stay read-only.
    if ($ReadOnly -or ($Direct -and $pending.Count)) {
        throw 'Missing or damaged portable tools. Run --prepare for managed tools or restore the custom toolchain.'
    }

    [ToolIntegrity]::CheckRoot($archives)
    [void][IO.Directory]::CreateDirectory($archives)
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    # Install-Tool only sees a fresh private destination. Retain the original
    # downloads folder and the upstream SHA-256 checks and retry logic.
    $Dir = Join-Path $RootPath ('.verify-' + [Guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($Dir)
    $scratch = Join-Path $Dir '.unpack'
    try {
        foreach ($tool in $pending) {
            Write-Host "Restoring $($tool.Name) from its verified archive"
            $installing.Name = $tool.Name
            $installing.Size = [int64]$tool.Size
            try { Install-Tool $tool }
            catch {
                if ($_.Exception.Message -notlike 'tar.exe could not unpack *') { throw }
                $NoTar = $true
                Install-Tool $tool
            }
            $new = Join-Path $Dir $tool.Name
            if (![ToolIntegrity]::Matches($new, $tool.Name)) { throw "Invalid extracted $($tool.Name) files." }
            $old = Join-Path $RootPath $tool.Name
            $backup = $null
            if ([IO.Directory]::Exists($old)) {
                $backup = "$old.invalid-$([Guid]::NewGuid().ToString('N'))"
                Move-ToolFolder $old $backup
                Write-Host "Preserved previous folder at $backup"
            }
            $installing.Before += $tool.Size
            try { Move-ToolFolder $new $old }
            catch {
                if ($backup) { Move-ToolFolder $backup $old }
                throw
            }
        }
        if (!$environmentOK) {
            Write-EnvFiles
            $fresh = Join-Path $Dir 'env.ps1'
            if (![ToolIntegrity]::TextMatches($fresh, $environmentHash)) { throw 'Unexpected environment script.' }
            if ([IO.File]::Exists($environmentPath)) {
                [IO.File]::Replace($fresh, $environmentPath, "$environmentPath.invalid-$([Guid]::NewGuid().ToString('N'))")
            } else { [IO.File]::Move($fresh, $environmentPath) }
        }
    } finally {
        if ([IO.Directory]::Exists($Dir)) { [IO.Directory]::Delete($Dir, $true) }
    }
}
