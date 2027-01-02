# Runs only under Build-QA.ps1 with an existing local signed baseline.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]$Base, [Parameter(Mandatory)]$Signer,
    [Parameter(Mandatory)][string]$ReviewFile, [string]$Output, [string]$Profile,
    [string]$BuildRoot, [string]$Engine, [switch]$WaitForEditor
)

$ErrorActionPreference='Stop'
. "$PSScriptRoot/../BuildWindow.ps1"
. "$PSScriptRoot/Symbols.ps1"
$projectRoot = [IO.Path]::GetFullPath("$PSScriptRoot/../../..")
$projectFile = "$projectRoot\FPSGAME.uproject"
$runUat = "$Engine\Engine\Build\BatchFiles\RunUAT.bat"
$baseGame = Get-QABuildRoot $BuildRoot $Base.Number
$baseEvidence = Get-QAPath (Get-QAReleaseRoot $BuildRoot $Base.Number) 'Evidence'
$baseInputs = Read-QAInputReceipt $Signer $BuildRoot $Base.Label
# A pre-fix EXE-only build would retain missing native icons in the old .ucas.
$proof = Read-QASigned (Get-QAPath $baseEvidence 'input-receipt.json') $Signer 'CodeInputs'
if (!$proof.PSObject.Properties['ContainerCoverage']) {throw 'No signed UI coverage. Full QA cook required.'}
Assert-QAVillageIconCoverage $baseEvidence
$payload = Get-QAPath $Output 'Windows'
$evidence = Get-QAPath $Output 'Evidence'
$main = 'FPSGAME/Binaries/Win64/FPSGAME.exe'
$logName = "$Profile-Code-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log'
$logFile = "$projectRoot\Saved\BuildPackage\$logName"
$drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Output))
if ($drive.DriveFormat -ne 'NTFS') { throw 'Fast assembly requires a local NTFS QA root.' }
$packRE = '^FPSGAME/Content/Paks/[^/]+\.(?:utoc|ucas|pak)$'
$copyBytes = ($Base.Files | Where-Object { $_.Path -notmatch $packRE } | Measure-Object Size -Sum).Sum
Assert-QARoom $Output ($copyBytes + 512MB) 4GB
Assert-QARoom $projectRoot 4GB 4GB
Assert-QAIdentity $baseGame $Base
if ((Get-QABootstrapHash $baseGame) -ne $Base.BootstrapHash -or
    [IO.Directory]::Exists("$baseGame/QAUpdater/Active") -or [IO.File]::ReadAllText("$baseGame/$qaGate") -cne '1') {
    throw 'Old QA build is incomplete or being updated.'
}
[void][IO.Directory]::CreateDirectory($evidence)
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($logFile))
[IO.File]::Copy($ReviewFile, "$evidence/review.json")
$reviewHash = Get-QAHash "$evidence/review.json"
Confirm-FpsRuntimeMaps -EngineRoot $Engine -OutFile "$evidence/map-plan.json"
if (![IO.File]::Exists("$baseEvidence/map-inputs.txt")) {
    throw 'This baseline predates streamed map protection. A full QA cook is required.'
}
$oldScope = (Get-Content -Raw -LiteralPath "$baseEvidence/scope-summary.json" | ConvertFrom-Json).scope
Confirm-FpsRuntimeMaps -EngineRoot $Engine -OutFile "$evidence/map-stage.json" -Referenced "$baseEvidence/ReferencedSet.txt" -Manifest "$baseGame/Manifest_UFSFiles_Win64.txt" -Native "$baseEvidence/map-inputs.txt" -Scope $oldScope
if ((Get-Content -Raw -LiteralPath "$evidence/review.json" | ConvertFrom-Json).from -ne $Base.Number) {
    throw 'Review references another code baseline.'
}
$before = "$Output/prebuild.json"
$arguments = @('BuildCookRun',"-project=$projectFile",'-noP4','-utf8output','-platform=Win64',
    '-targetplatform=Win64','-clientconfig=Development','-nocompileeditor','-build',
    '-skipcook','-skipstage','-skippak','-nodebuginfo','-ubtargs=-ProjectDefine:FPS_QA_BUILD=1')
Write-Output "Code only $($Base.Label) -> $Profile, log $logFile"
$result = Invoke-FpsV3Queue -Kind Package -AllEditors -Label "Package $Profile code" -Key "Package|$projectFile|$Profile|Code" -RequiredMB 8192 -MergeSeconds 0 -WaitForEditor:$WaitForEditor -WaitMinutes 360 -Work {
    param($jobInfo)
    Assert-QAHash "$evidence/review.json" $reviewHash
    Save-QAInputs $Engine $before "$baseInputs/code-inputs.json" "$evidence/review.json"
    & $runUat @arguments *> $logFile
    $status = $LASTEXITCODE
    $tail = Get-Content -LiteralPath $logFile -Tail 36
    if ($status -ne 0 -or !($tail -match 'AutomationTool exiting with ExitCode=0') -or
        !($tail -match '^BUILD SUCCESSFUL') -or
        (Select-String -LiteralPath $logFile -Pattern '\*{5,} (COOK|STAGE|ARCHIVE) COMMAND STARTED' -Quiet)) {
        throw "QA native game build failed or started an unexpected stage: $logFile"
    }
    $target = "$projectRoot/Binaries/Win64/FPSGAME.target"
    $exe = "$projectRoot/Binaries/Win64/FPSGAME.exe"
    # Require the same runtime dependencies, engine, target, plugins and build products.
    Assert-QAHash $target (Get-QAHash "$baseEvidence/FPSGAME.target")
    $oldExe = @($Base.Files | Where-Object Path -eq $main)
    if ($oldExe.Count -ne 1 -or (Get-QAHash $exe) -eq $oldExe[0].Hash) {
        throw 'Expected a new game binary for this code release.'
    }
    Save-QAInputs $Engine "$evidence/code-inputs.json" $before
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName("$payload/$main"))
    [IO.File]::Copy($exe,"$payload/$main")
    Assert-QAHash "$payload/$main" (Get-QAHash $exe)
    [IO.File]::Copy($target,"$evidence/FPSGAME.target")
    [IO.File]::Copy($logFile,"$evidence/$logName")
    $null = Save-QASymbols -Root $BuildRoot -Label $Profile -ExePath $exe -PdbPath "$projectRoot/Binaries/Win64/FPSGAME.pdb" -EvidenceDir $evidence
    return [ordered]@{ExitCode=0; State='Succeeded'; Log=$logFile}
}
if ($result.State -ne 'Succeeded' -or $result.ExitCode -ne 0) { throw "QA build stopped: $($result.Detail)" }

# Assemble by signed file name only. Never enumerate or copy user data. Only immutable
# content containers can share an NTFS file. Do not touch attributes of linked files.
$shared = 0L
$links = 0
foreach ($entry in $Base.Files) {
    if ($entry.Path -in @($main,$qaMarker)) { continue }
    $src = Get-QAPath $baseGame $entry.Path
    $dst = Get-QAPath $payload $entry.Path
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    if ($entry.Path -match $packRE) {
        [void](New-Item -ItemType HardLink -Path $dst -Target $src -ErrorAction Stop)
        $shared += $entry.Size
        $links++
    } else { [IO.File]::Copy($src,$dst) }
}
foreach ($name in 'scope-summary.json','ReferencedSet.txt','inputs.json','plan.txt','applied.txt','map-inputs.txt','world-containers.json','world-containers.csv','world-catalogs.json') {
    [IO.File]::Copy((Get-QAPath $baseEvidence $name),"$evidence/$name")
}
[ordered]@{
    base=$Base.Label; baseId=$Base.Id; reusedCook=$true; sharedContainers=$links
    sharedBytes=$shared; reviewHash=$reviewHash; log=$logName
} | ConvertTo-Json | Set-Content -LiteralPath "$evidence/code-release.json" -Encoding UTF8
Write-Output "Reused $links immutable containers ($shared bytes). No new cook."
