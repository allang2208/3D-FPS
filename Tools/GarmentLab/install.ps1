param([ValidateSet('apps','env','patterns','all')][string]$Group='all',
 [string]$Root='D:/FPS3D/_tools/GarmentLab',
 [string]$Python="$env:LOCALAPPDATA/Programs/Python/Python311/python.exe")
$ErrorActionPreference='Stop'
$env:TMP=$env:TEMP="$Root/tmp"
$env:PIP_CACHE_DIR="$Root/pip-cache"
$env:PYTHONNOUSERSITE="1"
$env:PIP_DISABLE_PIP_VERSION_CHECK="1"
$env:WARP_CACHE_PATH="$Root/warp-cache"
foreach($part in @('tmp','downloads','apps','env','logs')){New-Item -ItemType Directory -Force -Path "$Root/$part"|Out-Null}
function Get-GarmentArchive([string]$Name,[string]$Link,[string]$Path,[string]$Digest){
    $a="$Root/downloads/$Name.zip"
    if (!(Test-Path -LiteralPath $a)){
        curl.exe --retry 3 --max-time 420 --connect-timeout 30 -fsSL $Link -o "$a.part"
        if($LASTEXITCODE){throw "Download failed $Name"}
        if($Digest -and (Get-FileHash "$a.part").Hash -ne $Digest){throw "Unexpected digest $Name"}
        Move-Item -LiteralPath "$a.part" -Destination $a
    }
    if($Digest -and (Get-FileHash $a).Hash -ne $Digest){throw "Refuse unexpected archive $Name"}
    if(!(Test-Path "$Root/apps/$Path")) {
        [IO.Compression.ZipFile]::ExtractToDirectory($a,"$Root/apps/$Path")
    }
    Write-Output "$Name => $Root/apps/$Path"
}
if($Group -in @('apps','all')){
    $problems=@()
    foreach($item in (Get-Content "$PSScriptRoot/sources.json" -Raw|ConvertFrom-Json)){
        try {Get-GarmentArchive $item.name $item.url $item.name $item.sha256} catch {$problems+="$($item.name) $_";Write-Warning $_}
    }
    if($problems.Count){throw ($problems -join ' | ')}
}
if($Group -in @('env','all')){
    $folder="$Root/env/drape"
    if(!(Test-Path "$folder/Scripts/python.exe")){& $Python -m venv $folder;if($LASTEXITCODE){throw 'venv'}}
    $exe="$folder/Scripts/python.exe"
    $lock="$PSScriptRoot/drape-win64.txt"
    & $exe -m pip install -r $lock
    if($LASTEXITCODE){throw 'drape dependencies'}
    & $exe -m pip freeze | Set-Content "$Root/env/drape.freeze.txt" -Encoding utf8
}
if($Group -in @('patterns','all')){
    & "$PSScriptRoot/install_patterns.ps1" -Root $Root -Python $Python
}
