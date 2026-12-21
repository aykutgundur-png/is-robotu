# İş Robotu görevlerini kaldirir (veriler silinmez)
foreach ($ad in @('IsRobotu-Tarama', 'IsRobotu-Panel')) {
    if (Get-ScheduledTask -TaskName $ad -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $ad -Confirm:$false
        Write-Host "$ad kaldırıldı."
    } else {
        Write-Host "$ad zaten kayıtlı değil."
    }
}
Write-Host "Veriler (data klasörü, cv.json, config.json) korundu."
