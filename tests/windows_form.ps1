param([Parameter(Mandatory=$true)][string]$Exe, [Parameter(Mandatory=$true)][string]$Shortcut)
# Exercise the installed WinForms controls on a private STA message loop.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($Shortcut)
if ($link.TargetPath -ne $Exe -or $link.WorkingDirectory -ne [IO.Path]::GetDirectoryName($Exe) -or $link.Arguments) {
    throw 'The shortcut does not point at the installed launcher'
}
$assembly = [Reflection.Assembly]::LoadFrom($link.TargetPath)
$type = $assembly.GetType('Launcher', $true)
$flags = [Reflection.BindingFlags]'NonPublic,Instance'
$options = [System.Collections.Generic.List[string]]::new()
$options.Add('-FrameLimit 100')
[Windows.Forms.Application]::EnableVisualStyles()
$form = $type.GetConstructors($flags)[0].Invoke([object[]]@($null, $options.PSObject.BaseObject))
$panel = $type.GetField('actions', $flags).GetValue($form)
$message = $type.GetField('message', $flags).GetValue($form)
$form.StartPosition = 'Manual'
$form.Location = [Drawing.Point]::new(-20000, -20000)
$form.ShowInTaskbar = $false
$form.Add_Shown({
    try {
        $bitmap = [Drawing.Bitmap]::new($form.Width, $form.Height)
        $form.DrawToBitmap($bitmap, [Drawing.Rectangle]::new(0,0,$form.Width,$form.Height))
        $bitmap.Save($Shortcut + '.png', [Drawing.Imaging.ImageFormat]::Png)
        $bitmap.Dispose()
        $scale = $panel.Controls | Where-Object AccessibleName -eq 'Render scale'
        $low = $panel.Controls | Where-Object Text -eq 'Low Spec'
        $scale.SelectedIndex = 1
        $low.Checked = $true
        if (!$options.Contains('-Scale auto') -or !$options.Contains('-LowSpec')) { throw 'Missing scale presets' }
        $scale.SelectedIndex = 5
        if ($options.Contains('-Scale auto') -or !$options.Contains('-Scale 4')) { throw 'Manual scale did not replace Auto' }
        $scale.SelectedIndex = 0
        $low.Checked = $false
        if ($options.Contains('-Scale 4') -or $options.Contains('-LowSpec')) { throw 'Scale overrides survived reset' }
        $wheel = $panel.Controls | Where-Object Text -eq 'Wheel (F6)'
        $triggers = $panel.Controls | Where-Object Text -eq 'Racing triggers'
        $triggers.Checked = $true
        $wheel.Checked = $true
        if ($triggers.Checked -or $options.Contains('-Racing') -or !$options.Contains('-Wheel')) {
            throw 'Wheel selection did not replace the racing triggers'
        }
        $triggers.Checked = $true
        if ($wheel.Checked -or $options.Contains('-Wheel') -or !$options.Contains('-Racing')) {
            throw 'Racing triggers did not replace the wheel'
        }
        $triggers.Checked = $false
        foreach ($name in 'Mouse steering','Fullscreen') {
            $control = $panel.Controls | Where-Object Text -eq $name
            $control.Checked = $true
        }
        $play = $panel.Controls | Where-Object Text -eq 'Play'
        # Another file with the name of an image is refused at once, and the window stays ready.
        $field = $type.GetField('disc', $flags).GetValue($form)
        $known = $field.Text
        $field.Text = $Shortcut + '.iso'
        [IO.File]::WriteAllBytes($field.Text, (New-Object byte[] 40000))
        $play.PerformClick()
        [IO.File]::Delete($field.Text)
        if (!$panel.Enabled -or $message.Text -notmatch 'not a PlayStation 2 disc image') { throw "A wrong image was not refused at once: $($message.Text)" }
        $field.Text = $known
        $play.PerformClick()
        if ($panel.Enabled) { throw 'Play did not start a session' }
        $timer.Start()
    } catch { $script:problem = $_.Exception.Message; $form.Close() }
})
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 200
$timer.Add_Tick({
    if ($panel.Enabled) {
        $timer.Stop()
        if ($message.Text -ne 'Game closed.') { $script:problem = $message.Text }
        $form.Close()
    }
})
[Windows.Forms.Application]::Run($form)
$timer.Dispose()
if ($script:problem) { throw $script:problem }
Write-Output 'PASS shortcut and WinForms Play'
