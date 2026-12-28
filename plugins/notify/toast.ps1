# Shows a Windows notification. Runs in Windows PowerShell, which every Windows has and which can use WinRT types directly.
# Usage: powershell.exe -NoProfile -ExecutionPolicy Bypass -File toast.ps1 <title> [<body>]
param(
    [Parameter(Mandatory)][string]$Title,
    [string]$Body = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Windows shows notifications only from an app it knows. A name of our own shows "Claude Code" as the sender, and a click on
# the notification doesn't start another program.
$appId = 'avodahrwx.ClaudeCode.Notify'
$key = "HKCU:\Software\Classes\AppUserModelId\$appId"
if (-not (Test-Path -LiteralPath $key)) {
    $null = New-Item -Path $key -Force
    $null = New-ItemProperty -LiteralPath $key -Name DisplayName -Value 'Claude Code'
}

$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime]

$lines = @($Title, $Body) | Where-Object { $_ } | ForEach-Object { "<text>$([Security.SecurityElement]::Escape($_))</text>" }
$xml = [Windows.Data.Xml.Dom.XmlDocument]::new()
$xml.LoadXml("<toast><visual><binding template=`"ToastGeneric`">$(-join $lines)</binding></visual></toast>")
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)
