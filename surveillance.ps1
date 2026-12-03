Set-Location $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
$precedent = $null

while ($true) {
    $fichiersAvant = @(Get-ChildItem .\data -Filter 'snapshot_*.csv' |
        Select-Object -ExpandProperty FullName)

    & $python main.py snapshot
    if ($LASTEXITCODE -ne 0) {
        throw 'La collecte a échoué.'
    }

    $nouveaux = @(Get-ChildItem .\data -Filter 'snapshot_*.csv' |
        Where-Object { $_.FullName -notin $fichiersAvant })

    if ($nouveaux.Count -ne 1) {
        throw 'Le script attendait exactement un nouveau relevé.'
    }

    $actuel = $nouveaux[0].FullName

    if ($null -ne $precedent) {
        & $python main.py alert $precedent $actuel
        if ($LASTEXITCODE -ne 0) {
            throw 'La comparaison a échoué.'
        }
    }

    $precedent = $actuel
    Write-Host 'Prochain relevé dans 5 minutes...'
    Start-Sleep -Seconds 300
}