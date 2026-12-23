param([Parameter(Mandatory)][string]$Engine,[Parameter(Mandatory)][string]$Output)
# Builds the stand-in MESH worker of this pilot and lays out the folder the service expects.
# -Engine is the output of pilot/windows-tcp/build.ps1 (pinned Xray and the signed Wintun).
# Prints only the SHA-256 the session broker has to be built with.
$ErrorActionPreference='Stop'
if((go version) -ne 'go version go1.26.1 windows/amd64'){throw 'Go 1.26.1 Windows amd64 required'}
if(Test-Path $Output){throw 'Use a fresh output directory'}
New-Item -ItemType Directory $Output | Out-Null
$env:GOTOOLCHAIN='local';$env:CGO_ENABLED='0';$env:GOOS='windows';$env:GOARCH='amd64'
Push-Location (Join-Path $PSScriptRoot 'worker')
try{
 go vet ./... | Out-Host
 if($LASTEXITCODE -ne 0){throw 'Stand-in worker vet failed'}
 go build -trimpath -buildvcs=false '-ldflags=-s -w -buildid=' -o "$Output/fc-mesh.exe" . | Out-Host
 if($LASTEXITCODE -ne 0){throw 'Stand-in worker build failed'}
}finally{Pop-Location}
# The stand-in gets its packet path from the pinned Xray. The service itself verifies wintun.dll.
Copy-Item "$Engine/xray.exe","$Engine/wintun.dll" $Output
(Get-FileHash "$Output/fc-mesh.exe" -Algorithm SHA256).Hash.ToLower()
