# Author-side only. Keep updater generation 1 byte-identical for old clients.
function Save-QAInputs([string]$Engine, [string]$File, [string]$Reference='', [string]$Review='', [string]$Cutoff='') {
    $python = Join-Path $Engine 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
    $options = @('-B','-X','utf8',"$PSScriptRoot/code_inputs.py",$File)
    if ($Reference) { $options += @('--reference',$Reference) }
    if ($Review) { $options += @('--review',$Review) }
    if ($Cutoff) { $options += @('--adopt-before',$Cutoff) }
    & $python @options | Out-Host
    if ($LASTEXITCODE -ne 0 -or ![IO.File]::Exists($File)) { throw "QA input capture failed for $File" }
}

function Write-QAInputReceipt($Key,[string]$Label,[string]$Folder,[string]$Evidence,[string]$VersionPath) {
    $record = [ordered]@{
        Product='FPSGAME-Win64-QA'; Format=1; Kind='CodeInputs'; Label=$Label
        Version=(Get-QAHash $VersionPath); Inputs=(Get-QAHash "$Folder/code-inputs.json")
        Receipt=(Get-QAHash "$Evidence/FPSGAME.target"); Cook=(Get-QAHash "$Evidence/ReferencedSet.txt")
        Summary=(Get-QAHash "$Evidence/scope-summary.json")
    }
    if ($Label -ne 'QA_000001') {
        $record.MapInputs=Get-QAHash "$Evidence/map-inputs.txt"
        $record.MapCoverage=Get-QAHash "$Evidence/map-coverage.json"
        if ([IO.File]::Exists("$Evidence/world-containers.json")) {
            $record.ContainerCoverage=Get-QAHash "$Evidence/world-containers.json"
            $record.DungeonCatalogs=Get-QAHash "$Evidence/world-catalogs.json"
        }
    }
    Write-QASigned "$Folder/input-receipt.json" $Key $record
}

function Read-QAInputReceipt($Key,[string]$Root,[string]$Label) {
    if ($Label -cnotmatch '^QA_[0-9]{6}$') { throw 'Invalid release name.' }
    $releaseDir = Get-QAReleaseRoot $Root ([int]$Label.Substring(3))
    $evidence = Get-QAPath $releaseDir 'Evidence'
    $dir = $evidence
    if ($Label -eq 'QA_000001') {
        $dir = Get-QAPath $Root "CodeBases/$Label"
        if (![IO.Directory]::Exists($dir)) { $dir = Get-QAPath $Root "$Label/CodeBases/$Label" }
    }
    $record = Read-QASigned (Get-QAPath $dir 'input-receipt.json') $Key 'CodeInputs'
    if ($record.Label -cne $Label) { throw 'Incorrect code baseline.' }
    Assert-QAHash (Get-QAPath $releaseDir 'Windows/version.json') $record.Version
    Assert-QAHash (Get-QAPath $dir 'code-inputs.json') $record.Inputs
    Assert-QAHash (Get-QAPath $evidence 'FPSGAME.target') $record.Receipt
    Assert-QAHash (Get-QAPath $evidence 'ReferencedSet.txt') $record.Cook
    Assert-QAHash (Get-QAPath $evidence 'scope-summary.json') $record.Summary
    if (!$record.PSObject.Properties['MapInputs'] -or !$record.PSObject.Properties['MapCoverage']) {
        throw 'This build lacks verified streamed maps. Use a fresh cook with -ReuseFrom.'
    }
    Assert-QAHash (Get-QAPath $evidence 'map-inputs.txt') $record.MapInputs
    Assert-QAHash (Get-QAPath $evidence 'map-coverage.json') $record.MapCoverage
    if ($record.PSObject.Properties['ContainerCoverage']) {
        Assert-QAHash (Get-QAPath $evidence 'world-containers.json') $record.ContainerCoverage
        Assert-QAHash (Get-QAPath $evidence 'world-catalogs.json') $record.DungeonCatalogs
    }
    return $dir
}

function Assert-QARoom([string]$Folder, [long]$Bytes, [long]$Reserve=2GB) {
    $volume = [IO.DriveInfo]::new([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Folder)))
    if ($volume.AvailableFreeSpace -lt ($Bytes + $Reserve)) {
        throw ("{0} has {1:N2} GiB free, need {2:N2} GiB including reserve" -f $volume.Name,($volume.AvailableFreeSpace/1GB),(($Bytes+$Reserve)/1GB))
    }
}

function Assert-QARotationRoom([string]$Root,[long]$Bytes,$Previous) {
    # Keep the normal 64 GiB free-space budget after retirement. During the
    # two-slot window only count independent on-disk containers, never saves,
    # links, caches, sparse or compressed files. Nothing is removed here.
    $volume=[IO.DriveInfo]::new([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Root)))
    if ($volume.AvailableFreeSpace -ge ($Bytes+64GB)) { return }
    Assert-QARoom $Root $Bytes 32GB
    $active=Get-QACurrentVersion $Root
    if (!$active -or $active.Id -cne $Previous.Id) { throw 'Cannot budget another release as Current.' }
    [long]$credit=0
    foreach ($row in $active.Files) {
        if ($row.Path -notmatch '^FPSGAME/Content/Paks/[^/]+\.(utoc|ucas|pak)$') { continue }
        $file=Get-Item -LiteralPath (Get-QAPath $Root ('Current/Windows/'+$row.Path)) -Force
        if ($file.LinkType -or $file.Length -ne $row.Size -or
            ($file.Attributes -band ([IO.FileAttributes]::Compressed -bor [IO.FileAttributes]::SparseFile))) { continue }
        $credit+=$file.Length
    }
    $reserve=[Math]::Max([long]32GB,[long](64GB-$credit))
    Assert-QARoom $Root $Bytes $reserve
    Write-Warning ('Temporary rotation headroom {0:N1} GiB. After verifying Current, retire the archived previous slot manually.' -f (($volume.AvailableFreeSpace-$Bytes)/1GB))
}
