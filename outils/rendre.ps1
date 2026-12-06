# Rend chaque diapo d'un .pptx en PNG avec Microsoft PowerPoint (Windows).
# Ouvrir le fichier ici vérifie aussi qu'il s'ouvre sans erreur.
# Usage : powershell -ExecutionPolicy Bypass -File outils\rendre.ps1 sortie\exemple.pptx sortie\rendu
param([Parameter(Mandatory)][string]$Pptx, [Parameter(Mandatory)][string]$Dossier)
$ErrorActionPreference = 'Stop'
$Pptx = (Resolve-Path $Pptx).Path
New-Item -ItemType Directory -Force $Dossier | Out-Null
$Dossier = (Resolve-Path $Dossier).Path
Get-ChildItem $Dossier -Filter *.png | Remove-Item -Force
$app = New-Object -ComObject PowerPoint.Application
try {
    # ReadOnly, Untitled, sans fenêtre
    $pres = $app.Presentations.Open($Pptx, -1, 0, 0)
    $n = $pres.Slides.Count
    for ($i = 1; $i -le $n; $i++) {
        $pres.Slides.Item($i).Export((Join-Path $Dossier ('diapo_{0:D2}.png' -f $i)), 'PNG', 1280, 720)
    }
    $pres.Close()
    Write-Output "OK : $n diapos rendues dans $Dossier"
} finally {
    $app.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
