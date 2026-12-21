# İş Robotu kurulum betiği (Windows PowerShell 5.1)
$ErrorActionPreference = 'Stop'
$klasor = $PSScriptRoot

$python = (Get-Command python -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonw)) {
    throw "pythonw.exe bulunamadı: $pythonw"
}

Write-Host "Gerekli paketler kuruluyor..."
& $python -m pip install -r (Join-Path $klasor 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw "pip kurulumu başarısız oldu." }

foreach ($cift in @(@('config.ornek.json', 'config.json'), @('cv.ornek.json', 'cv.json'))) {
    $kaynak = Join-Path $klasor $cift[0]
    $hedef = Join-Path $klasor $cift[1]
    if (-not (Test-Path -LiteralPath $hedef)) {
        Copy-Item -LiteralPath $kaynak -Destination $hedef
        Write-Host "$($cift[1]) oluşturuldu."
    }
}

$kullanici = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $kullanici -LogonType Interactive -RunLevel Limited

# Tarama görevi: günde 4 kez
$taramaEylem = New-ScheduledTaskAction -Execute $pythonw -Argument '"tara.py"' -WorkingDirectory $klasor
$taramaTetik = @(
    (New-ScheduledTaskTrigger -Daily -At '09:00'),
    (New-ScheduledTaskTrigger -Daily -At '13:00'),
    (New-ScheduledTaskTrigger -Daily -At '17:00'),
    (New-ScheduledTaskTrigger -Daily -At '21:00')
)
$taramaAyar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName 'IsRobotu-Tarama' -Action $taramaEylem -Trigger $taramaTetik -Settings $taramaAyar -Principal $principal -Force | Out-Null
Write-Host "IsRobotu-Tarama görevi kaydedildi (09:00, 13:00, 17:00, 21:00)."

# Panel görevi: oturum açılışında
$panelEylem = New-ScheduledTaskAction -Execute $pythonw -Argument '"panel.py"' -WorkingDirectory $klasor
$panelTetik = New-ScheduledTaskTrigger -AtLogOn -User $kullanici
$panelAyar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 0)
Register-ScheduledTask -TaskName 'IsRobotu-Panel' -Action $panelEylem -Trigger $panelTetik -Settings $panelAyar -Principal $principal -Force | Out-Null
Write-Host "IsRobotu-Panel görevi kaydedildi (oturum açılışında başlar)."

Start-ScheduledTask -TaskName 'IsRobotu-Panel'

Write-Host ""
Write-Host "Kurulum tamamlandı. Sonraki adımlar:"
Write-Host "  1. cv.json dosyasını kendi bilgilerinle doldur."
Write-Host "  2. config.json dosyasını düzenle (anahtar kelimeler, konum, Telegram token ve chat_id)."
Write-Host "  3. Paneli aç: http://localhost:8770"
Write-Host "  4. Denemek için şu komutu çalıştır: python tara.py"
