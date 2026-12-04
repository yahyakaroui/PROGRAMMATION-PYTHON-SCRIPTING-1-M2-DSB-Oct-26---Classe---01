param(
    [string]$Interface = 'Wi-Fi',
    [switch]$VerifierSeulement
)

$ErrorActionPreference = 'Stop'
$racineProjet = Split-Path -Parent $PSScriptRoot
$frontendProjet = Join-Path $racineProjet 'frontend'
$adressePC = Get-NetIPAddress -InterfaceAlias $Interface -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '169.254.*' -and $_.IPAddress -ne '127.0.0.1' } |
    Select-Object -First 1 -ExpandProperty IPAddress
if (-not $adressePC) { throw "Aucune IPv4 sur $Interface. Connectez le PC au Wi-Fi ou utilisez -Interface 'Ethernet'." }

$apiLocale = "http://${adressePC}:8000"
$metroLocal = "http://${adressePC}:8081"
Write-Host "Backend a ouvrir dans le navigateur DU TELEPHONE : $apiLocale/health"
Write-Host "Expo a ouvrir dans le navigateur DU TELEPHONE : $metroLocal/status"
Write-Host "Adresse Expo Go : exp://${adressePC}:8081"
Write-Host 'Le PC et le telephone doivent pouvoir communiquer sur ce reseau Wi-Fi.'
try {
    $health = Invoke-RestMethod "$apiLocale/health" -TimeoutSec 5
    if ($health.status -ne 'ok') { throw 'Reponse health inattendue' }
    Write-Host 'Backend : OK depuis le PC (cela ne prouve pas encore la connexion depuis le telephone).'
} catch {
    Write-Warning "Backend inaccessible. Dans un autre terminal a la racine : & '.\.venv\Scripts\python.exe' -m uvicorn backend.app:app --host 0.0.0.0 --port 8000"
}

if ($VerifierSeulement) {
    try {
        $manifestExpo = Invoke-RestMethod "$metroLocal/" -Headers @{'Accept'='application/expo+json';'Expo-Platform'='android'} -TimeoutSec 10
        Write-Host "Expo : $($manifestExpo.runtimeVersion) ; bundle : $($manifestExpo.launchAsset.url)"
    } catch { Write-Warning 'Expo ne repond pas encore sur 8081.' }
    return
}

if (Get-NetTCPConnection -State Listen -LocalPort 8081 -ErrorAction SilentlyContinue) {
    throw 'Expo tourne deja sur 8081. Faites Ctrl+C dans son terminal, puis relancez ce script pour obtenir un nouveau QR code.'
}
# Le mobile deduit l'adresse du backend depuis le serveur Expo courant.
# Ne pas reecrire .env.local : il peut contenir d'autres reglages.
$env:EXPO_PUBLIC_API_URL = 'auto'
$env:REACT_NATIVE_PACKAGER_HOSTNAME = $adressePC
Push-Location $frontendProjet
try {
    & node '.\node_modules\expo\bin\cli' start --go --lan --clear --port 8081
    if ($LASTEXITCODE -ne 0) { throw "Expo s'est termine avec le code $LASTEXITCODE." }
} finally {
    Pop-Location
}
