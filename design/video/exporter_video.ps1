# Exporte la présentation en vidéo MP4 avec PowerPoint (Morph et animations compris).
# Usage : powershell -ExecutionPolicy Bypass -File design\video\exporter_video.ps1 -Pptx sortie\video\site.pptx -Mp4 sortie\video\site.mp4
param([Parameter(Mandatory)][string]$Pptx, [Parameter(Mandatory)][string]$Mp4, [int]$Hauteur = 1080, [int]$Ips = 30)
$Pptx = (Resolve-Path $Pptx).Path
$Mp4 = [IO.Path]::GetFullPath($Mp4)
if (Test-Path $Mp4) { Remove-Item $Mp4 -Force }
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($Pptx, $true, $false, $false)
# CreateVideo(fichier, minutages enregistrés, durée par défaut, hauteur, images/s, qualité 0-100)
$pres.CreateVideo($Mp4, $true, 2, $Hauteur, $Ips, 92)
$debut = Get-Date
while ($pres.CreateVideoStatus -eq 1 -or $pres.CreateVideoStatus -eq 2) {
    Start-Sleep -Seconds 2
    if (((Get-Date) - $debut).TotalMinutes -gt 15) { Write-Error 'Export trop long'; break }
}
$etat = $pres.CreateVideoStatus
$pres.Close()
$app.Quit()
if ($etat -eq 3) { Write-Output "OK : $Mp4" } else { Write-Error "Échec de l'export (état $etat)"; exit 1 }
