# -MeshWorker: a directory produced by scripts/build_desktop_mesh.py --os windows from the accepted
# native sources (the Client builds workflow cross-builds it on Linux). Without it the build has no MESH.
param([switch]$SignedRelease, [string]$SigningThumbprint=$env:FC_SIGNING_THUMBPRINT, [string]$MeshWorker='')
$ErrorActionPreference='Stop'
trap {
    $message=($_.Exception.Message+' at '+$_.InvocationInfo.PositionMessage).Replace('%','%25').Replace("`r",'%0D').Replace("`n",'%0A')
    Write-Host "::error::$message"
    exit 1
}
Set-Location $PSScriptRoot
[xml]$project=Get-Content FamilyConnect.csproj -Raw
$versions=@($project.Project.PropertyGroup.Version | Where-Object { $_ })
if($versions.Count -ne 1 -or $versions[0] -notmatch '^\d+\.\d+\.\d+$'){throw 'One exact project version is required'}
$version=[string]$versions[0]
function Check-Exit { if($LASTEXITCODE -ne 0){throw "Build command failed: $LASTEXITCODE"} }
if($SignedRelease -and $SigningThumbprint -notmatch '^[0-9a-fA-F]{40}$') { throw 'A trusted code-signing certificate is required for signed releases.' }
New-Item -ItemType Directory -Force build,dist | Out-Null
$vendor=Join-Path $PSScriptRoot 'build/wireguard-windows'
if(-not(Test-Path $vendor)) {
    # Both copies are official. The exact commit below makes it all the same which of them answers.
    git clone https://github.com/WireGuard/wireguard-windows $vendor
    if($LASTEXITCODE -ne 0){ git clone https://git.zx2c4.com/wireguard-windows $vendor }
    Check-Exit
}
git -C $vendor checkout --force --detach a4b7f47672b393698127ca14a58f5953bc8b5217
Check-Exit
# WireGuard uses its own Go fork; do not leak that toolchain into the pinned Xray build.
$toolchainNames=@('PATH','GOROOT','GOPATH','GOTOOLCHAIN','GOWORK','GOOS','GOARCH','CGO_ENABLED','CC','CGO_CFLAGS')
$toolchainBefore=@{}
foreach($name in $toolchainNames){$toolchainBefore[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
try { & "$PSScriptRoot/build-tunnel.ps1" -Vendor $vendor }
finally { foreach($name in $toolchainNames){[Environment]::SetEnvironmentVariable($name,$toolchainBefore[$name],'Process')} }
$meshHash=''
if($MeshWorker){
    # The worker is not reproducible bit for bit, so the application is bound to this exact file:
    # its SHA-256 becomes build metadata, and the service starts no other worker.
    $MeshWorker=(Resolve-Path $MeshWorker).Path
    $meshBinary=Join-Path $MeshWorker 'fc-mesh.exe'
    $meshManifest=Get-Content (Join-Path $MeshWorker 'build.json') -Raw | ConvertFrom-Json -AsHashtable
    $meshReference=Get-Content ../../packaging/windows/native-reference.json -Raw | ConvertFrom-Json
    $meshHash=(Get-FileHash $meshBinary -Algorithm SHA256).Hash.ToLower()
    if($meshManifest.os -ne 'windows' -or $meshManifest.arch -ne 'amd64' -or $meshManifest.source_digest -ne $meshReference.native_source_digest -or $meshManifest.files['fc-mesh.exe'].sha256 -ne $meshHash){throw 'Unaccepted MESH worker'}
    $meshVersion=& $meshBinary --version | ConvertFrom-Json
    Check-Exit
    if($meshVersion.os -ne 'windows' -or $meshVersion.source_manifest -ne $meshReference.native_source_digest -or $meshVersion.bridge_protocol -ne 1 -or $meshVersion.materials_protocol -ne 1){throw 'MESH worker does not report the accepted sources'}
    # The test project then also checks this client against the real worker's pipes.
    $env:FC_MESH_WORKER=$meshBinary
}
dotnet run --project Tests/Tests.csproj -c Release
Check-Exit
$publish=@('publish','FamilyConnect.csproj','-c','Release','-r','win-x64','--self-contained','true','-o','build/publish')
if($meshHash){$publish+="-p:MeshWorkerSha256=$meshHash"}
dotnet @publish
Check-Exit
python check_installer_host.py build/publish/FamilyConnect.exe
Check-Exit
Copy-Item "$vendor/embeddable-dll-service/amd64/tunnel.dll" build/publish/
$tcpOutput=Join-Path $env:RUNNER_TEMP ('fc-client-tcp-'+[guid]::NewGuid().ToString('N'))
& "$PSScriptRoot/../../pilot/windows-tcp/build.ps1" -Output $tcpOutput
Check-Exit
$expected=@{'xray.exe'='74475d8c4f68dd07bef754e56778eb2a9061e4dfcc954fa008b912a989bd848a';'wintun.dll'='e5da8447dc2c320edc0fc52fa01885c103de8c118481f683643cacc3220dafce'}
foreach($name in $expected.Keys){if((Get-FileHash "$tcpOutput/$name" -Algorithm SHA256).Hash.ToLower() -ne $expected[$name]){throw "Unaccepted TCP binary: $name"}}
New-Item -ItemType Directory -Force build/publish/tcp | Out-Null
Copy-Item "$tcpOutput/*" build/publish/tcp/ -Recurse -Force
if($MeshWorker){
    # The worker loads Wintun from its own folder; it gets the same verified copy as the TCP engine.
    New-Item -ItemType Directory -Force build/publish/mesh | Out-Null
    Copy-Item $meshBinary,(Join-Path $MeshWorker 'build.json'),(Join-Path $MeshWorker 'dependencies.json'),"$tcpOutput/wintun.dll" build/publish/mesh/
    Copy-Item (Join-Path $MeshWorker 'licenses') build/publish/mesh/ -Recurse -Force
    Copy-Item "$tcpOutput/licenses/Wintun.txt" build/publish/mesh/licenses/
    if((Get-FileHash build/publish/mesh/fc-mesh.exe -Algorithm SHA256).Hash.ToLower() -ne $meshHash){throw 'MESH worker changed during the build'}
}
$awgOutput=Join-Path $env:RUNNER_TEMP ('fc-client-awg-'+[guid]::NewGuid().ToString('N'))
& "$PSScriptRoot/../../pilot/windows-awg/build.ps1" -Output $awgOutput
Check-Exit
if((Get-FileHash "$awgOutput/fc-awg.exe" -Algorithm SHA256).Hash.ToLower() -ne 'e3d11b9552eb8ed84776cf16a8c240e90b4b9ff0d361519c840909ca5f97fdb6'){throw 'Unaccepted AWG worker'}
New-Item -ItemType Directory -Force build/publish/awg | Out-Null
Copy-Item "$awgOutput/fc-awg.exe","$awgOutput/wintun.dll","$awgOutput/build.json" build/publish/awg/
Copy-Item "$awgOutput/licenses" build/publish/awg/ -Recurse -Force
$awgManifest=Get-Content "$awgOutput/build.json" -Raw | ConvertFrom-Json -AsHashtable
$awgManifest.files.Remove('peer-fixture.exe')
$awgManifest | ConvertTo-Json -Depth 4 | Set-Content build/publish/awg/build.json

Invoke-WebRequest 'https://download.wireguard.com/wireguard-nt/wireguard-nt-1.1.zip' -OutFile build/wireguard-nt.zip
if((Get-FileHash build/wireguard-nt.zip -Algorithm SHA256).Hash -ne 'DCEB30A9BC4BE48CCE0F74160FC88A585A2C2627366E8F846FC6658F9038DACE'){throw 'WireGuardNT checksum mismatch'}
Expand-Archive build/wireguard-nt.zip -DestinationPath build/driver -Force
$driver='build/driver/wireguard-nt/bin/amd64/wireguard.dll'
$signature=Get-AuthenticodeSignature $driver
if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'WireGuard'){throw 'WireGuardNT signature invalid'}
Copy-Item $driver build/publish/
New-Item -ItemType Directory -Force build/publish/licenses | Out-Null
Copy-Item build/driver/wireguard-nt/LICENSE.txt build/publish/licenses/WireGuardNT.txt
Copy-Item "$vendor/COPYING" build/publish/licenses/WireGuard-Windows.txt
Copy-Item THIRD-PARTY.md build/publish/licenses/
Copy-Item ../assets/fonts/roboto-LICENSE.txt build/publish/licenses/Roboto.txt
Copy-Item ../assets/maps/NOTICE.txt build/publish/licenses/Land.txt
$bcLicense=Get-ChildItem "$env:USERPROFILE/.nuget/packages/bouncycastle.cryptography/2.7.0" -Recurse -File | Where-Object { $_.Name -match '^LICENSE' } | Select-Object -First 1
if(-not $bcLicense){throw 'Bouncy Castle license missing'}
Copy-Item $bcLicense.FullName build/publish/licenses/BouncyCastle.txt
Copy-Item ../../docs/windows-native.ru.md,../../docs/windows-native.en.md build/publish/
$iscc="${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if(-not(Test-Path $iscc)){throw 'Install Inno Setup 6 on the build machine.'}
$argsList=@("/DAppVersion=$version",'setup.iss')
if($SignedRelease){
    $signTool=(Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe"|Sort-Object FullName|Select-Object -Last 1).FullName
    if(-not $signTool){throw 'Windows SDK SignTool required'}
    foreach($file in @('FamilyConnect.exe','FamilyConnect.dll','tunnel.dll')){
        & $signTool sign /sha1 $SigningThumbprint /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 "build/publish/$file"
        Check-Exit
        $sig=Get-AuthenticodeSignature "build/publish/$file"
        if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $SigningThumbprint){throw 'Signature verification failed'}
    }
    $signCommand='"'+$signTool+'" sign /sha1 '+$SigningThumbprint+' /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $f'
    $argsList+=@('/DSignedRelease','/DBuildLabel=signed',('/Sfamilyconnect='+$signCommand))
}
& $iscc @argsList
Check-Exit
if($SignedRelease){
    $sig=Get-AuthenticodeSignature "dist/FamilyConnect-Setup-$version-signed.exe"
    if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $SigningThumbprint){throw 'Installer signature verification failed'}
}
Get-ChildItem dist/*.exe|ForEach-Object { $h=Get-FileHash $_ -Algorithm SHA256; "$($h.Hash.ToLower())  $($_.Name)" }|Set-Content dist/SHA256SUMS
