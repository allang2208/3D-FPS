# Simulation only. A synthetic project has no engine, queue, real player directory or publisher.
param([Parameter(Mandatory)][string]$Sandbox, [Parameter(Mandatory)][string]$Cache)
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath("$PSScriptRoot/..")
$root = "$Sandbox/builds"
$mock = "$Sandbox/mock"
$qa = "$mock/Tools/Build/QA"
$utf = [Text.UTF8Encoding]::new($true)
function Put([string]$Path,[string]$Text) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path,$Text,$utf)
}
if (Test-Path -LiteralPath $mock) { throw 'A fresh sandbox is required.' }
[void][IO.Directory]::CreateDirectory($qa)
foreach ($name in @('Build-QA.ps1','Make-Patch.ps1','Common.ps1','Apply-Patch.ps1','Update.cmd','QA-Readme.txt')) {
    [IO.File]::Copy("$source/$name","$qa/$name")
}
$author = [IO.File]::ReadAllText("$source/Authoring.ps1")
$start = $author.IndexOf('    $options = [Security.Cryptography.CspParameters]')
$end = $author.IndexOf('    $xml = $rsa.ToXmlString')
if ($start -lt 0 -or $end -lt $start) { throw 'Cannot isolate publisher.' }
$ephemeral = @'
    $rsa = [Security.Cryptography.RSACryptoServiceProvider]::new()
    $rsa.PersistKeyInCsp = $false
    $rsa.ImportParameters($fixtureSigner.ExportParameters($true))

'@
Put "$qa/Authoring.ps1" ($author.Substring(0,$start) + $ephemeral + $author.Substring($end))
$scope = [IO.File]::ReadAllText("$source/CookScope.ps1")
$confirm = $scope.IndexOf("function Confirm-FpsQACookScope")
if ($confirm -lt 0) { throw 'Missing cook release gate.' }
$mockPlan = @'
function New-FpsQACookPlan($ProjectRoot,$EngineRoot,$ScopeId) {
    $dst="$ProjectRoot/Saved/BuildPackage/Scope/$ScopeId"
    Put "$dst/plan.txt" '+/Game/GameMaps/DayNight_Lighting'
    Put "$dst/inputs.json" '{}'
    Put "$dst/applied.txt" "# $ScopeId"
}

'@
Put "$qa/CookScope.ps1" ($mockPlan + $scope.Substring($confirm))
$fixtureSigner = [Security.Cryptography.RSACryptoServiceProvider]::new(3072)
$fixtureSigner.PersistKeyInCsp = $false
$runner = [IO.File]::ReadAllText("$source/../Build-Package.ps1")
$uatCall = '& $runUat @uatArgs *> $logFile'
if (!$runner.Contains($uatCall)) { throw 'Unknown packaging entry. Refuse to run.' }
Put "$qa/../Build-Package.ps1" ($runner.Replace($uatCall,'New-FakeArchive; $LASTEXITCODE=0'))
Put "$mock/Engine/Build/BatchFiles/RunUAT.bat" '@exit /b 99'
Put "$mock/Config/DefaultGame.ini" "+MapsToCook=(FilePath=""/Game/GameMaps/DayNight_Lighting"")"
Put "$mock/Content/GameMaps/DayNight_Lighting.umap" 'dummy'
Put "$mock/Config/Packaging/RequiredRuntimePackages.txt" '/Game/GameMaps/DayNight_Lighting'
Put "$qa/../BuildWindow.ps1" @'
function Invoke-FpsV3Queue {
    param($Kind,[switch]$AllEditors,$Label,$Key,$RequiredMB,$MergeSeconds,[switch]$WaitForEditor,$WaitMinutes,[scriptblock]$Work)
    if ($Kind -ne 'Package' -or !$AllEditors -or $MergeSeconds -ne 0) { throw 'Queue arguments changed.' }
    & $Work @{}
}
function New-FakeArchive {
    foreach ($arg in @('-manifests','-prereqs','-pak','-iostore','-compressed','-nodebuginfo','-ubtargs=-ProjectDefine:FPS_QA_BUILD=1','-map=/Game/GameMaps/DayNight_Lighting')) {
        if ($uatArgs -notcontains $arg) { throw "Missing UAT argument $arg" }
    }
    Put $logFile 'SIMULATION. No UE.'
    Put "$projectRoot/Saved/Cooked/Windows/FPSGAME/Metadata/ReferencedSet.txt" '/Game/GameMaps/DayNight_Lighting'
    Put "$projectRoot/Binaries/Win64/FPSGAME.target" '{"Configuration":"Development","Platform":"Win64","AdditionalProperties":[{"Name":"FPSGAMEFriendQA","Value":"1"}]}'
    $win = "$ArchiveDir/Windows"
    $paks = "$win/FPSGAME/Content/Paks"
    Put "$win/FPSGAME.exe" 'dummy bootstrap'
    Put "$win/FPSGAME/Binaries/Win64/FPSGAME.exe" "dummy game $Number"
    Put "$win/Engine/Extras/Redist/en-us/vc_redist.x64.exe" 'dummy redist'
    foreach ($i in @(0,1,10,40,100,230)) {
        Put "$paks/pakchunk$i-Windows.pak" "common $i"
    }
    Put "$paks/pakchunk40-Windows.utoc" "index $Number"
    Put "$paks/global.utoc" 'global index'
    Put "$paks/global.ucas" 'global data'
    $payload = [byte[]]::new(1048576)
    [Random]::new(73).NextBytes($payload)
    $payload[54321]=$Number
    $payload[1000000]=$Number
    [IO.File]::WriteAllBytes("$paks/pakchunk40-Windows.ucas",$payload)
    if ($Number -eq 1) { Put "$paks/retired.pak" 'remove only if pristine' }
    if ($Number -ge 2) { Put "$paks/added.pak" "added $Number" }
    if ($Number -eq 3) { Put "$win/FPSGAME/Plugins/Test/new.bin" 'new path' }
    if ($Number -eq 5) { Put "$paks/orphan.ucas" 'unpaired data' }
    if ($Number -eq 6) { Put "$paks/bad.utoc" 'unpaired index' }
    if ($Number -eq 7) { Put "$win/FPSGAME/Saved/SaveGames/Guest.sav" 'never publish' }
    if ($Number -eq 8) { Put "$paks/pakchunk40-Windows_s1.ucas" 'valid partition' }
    if ($Number -eq 9) { Put "$projectRoot/Binaries/Win64/FPSGAME.target" '{"Configuration":"Development","Platform":"Win64","AdditionalProperties":[]}' }
    if ($Number -eq 10) { Put "$win/FPSGAME/Binaries/Win64/Player.sav" 'never publish' }
    if ($Number -eq 11) { [IO.File]::WriteAllBytes("$paks/pakchunk40-Windows.ucas",[byte[]]@()) }
}
'@
try {
    foreach ($n in 1,2,3,4) {
        $family = if ($n -eq 4) { 2 } else { 1 }
        & "$qa/Build-QA.ps1" -Number $n -Root $root -Cache $Cache -EngineRoot $mock -SaveFamily $family
    }
    foreach ($pair in @('12','23','13')) {
        & "$qa/Make-Patch.ps1" -Root $root -Cache $Cache -From $pair.Substring(0,1) -To $pair.Substring(1,1)
    }
    try {
        & "$qa/Make-Patch.ps1" -Root $root -Cache $Cache -From 1 -To 4
        throw 'Different save family was accepted.'
    } catch { if ($_.Exception.Message -notlike '*within the same save family*') { throw } }
    $bad = [ordered]@{ '5'='*orphan*'; '6'='*bad.utoc*'; '7'='*User data*'; '9'='*QA build identity*'
                      '10'='*Not a distributable*'; '11'='*empty*' }
    foreach ($n in $bad.Keys) {
        $err = ''
        try { & "$qa/Build-QA.ps1" -Number $n -Root $root -Cache $Cache -EngineRoot $mock }
        catch { $err=$_.Exception.Message }
        if ($err -notlike $bad[$n] -or (Test-Path -LiteralPath ("$root/QA_{0:D6}" -f [int]$n))) {
            throw "Invalid fixture $n was published or rejected for a different reason: $err"
        }
        Write-Host "BLOCKED $n $err"
    }
    & "$qa/Build-QA.ps1" -Number 8 -Root $root -Cache $Cache -EngineRoot $mock
} catch { Write-Host $_.ScriptStackTrace; throw }
finally { $fixtureSigner.Dispose() }
