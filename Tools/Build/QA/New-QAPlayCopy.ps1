# Default to the single developer installation. Extra copies require an explicit destination.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$Number,
    [string]$Root='F:\FPSGAMEData\Builds\QA',
    [string]$PlayRoot=''
)
if (!$PlayRoot) {
    & "$PSScriptRoot/Set-QACurrent.ps1" -Number $Number -Root $Root
    return
}
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
$label=Get-QALabel $Number
$source=Get-QABuildRoot $Root $Number
$dest=Get-QAPath $PlayRoot $label
if (Test-Path -LiteralPath $dest) { throw "Existing test installation preserved: $dest" }
$public=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
try {
    $versionFile=Get-QAPath $source 'version.json'
    $ver=Read-QAVersion $versionFile $public
    if ($ver.Label -cne $label -or (Get-QABootstrapHash $source) -ne $ver.BootstrapHash) { throw 'Invalid installation source.' }
    Assert-QAIdentity $source $ver
    if ([IO.File]::ReadAllText((Get-QAPath $source $qaGate)) -cne '1' -or
        [IO.Directory]::Exists((Get-QAPath $source 'QAUpdater/Active'))) { throw 'Update in progress.' }
    $containers='^FPSGAME/Content/Paks/[^/]+\.(?:utoc|ucas|pak)$'
    if ([IO.Path]::GetPathRoot($source) -ne [IO.Path]::GetPathRoot($dest) -or
        [IO.DriveInfo]::new([IO.Path]::GetPathRoot($dest)).DriveFormat -ne 'NTFS') {
        throw 'A local play copy must be on the same NTFS drive as its signed baseline.'
    }
    [long]$bytes=($ver.Files|Where-Object {$_.Path -notmatch $containers}|Measure-Object Size -Sum).Sum
    Assert-QARoom $dest ($bytes+16MB)
    $work=New-QAWorkDir $PlayRoot $label
    $names=@($ver.Files.Path)+@('Update.cmd','QA-Readme.txt','version.json',$qaGate,
        'QAUpdater/Apply-Patch.ps1','QAUpdater/Common.ps1','QAUpdater/hpatchz.exe',
        'QAUpdater/Publisher.xml','QAUpdater/HDiffPatch-LICENSE.txt')
    foreach ($name in $names) {
        $from=Get-QAPath $source $name
        $to=Get-QAPath $work $name
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
        if ($name -match $containers) {
            [void](New-Item -ItemType HardLink -Path $to -Target $from -ErrorAction Stop)
        } else {
            [IO.File]::Copy($from,$to,$false)
        }
    }
    Assert-QAHash "$work/version.json" (Get-QAHash $versionFile)
    if ((Get-QABootstrapHash $work) -ne $ver.BootstrapHash) { throw 'Player bootstrap differs from release.' }
    Assert-QAInstalled $work $ver
    [IO.Directory]::Move($work,$dest)
    Write-Output "Ready for manual launch: $dest\FPSGAME.exe"
} finally { $public.Dispose() }
