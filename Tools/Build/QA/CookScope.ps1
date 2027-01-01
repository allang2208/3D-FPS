# Complete this explicit asset operation before requesting the Package ticket.
function Initialize-FpsQAVillageIcons([string]$ProjectRoot,[string]$EngineRoot,[string]$ScopeId) {
    if ($env:FPSGAME_QUEUE_BATCH -or $ScopeId -cnotmatch '^[a-f0-9]{32}$') {
        throw 'Full QA preparation requires a top-level release and a fresh scope.'
    }
    $previousScope=$env:FPSGAME_VILLAGE_ICON_SCOPE
    $env:FPSGAME_VILLAGE_ICON_SCOPE=$ScopeId
    $log=Join-Path $ProjectRoot "Saved/BuildPackage/village-icons-$ScopeId.log"
    $scriptPath=Join-Path $ProjectRoot 'Tools/Build/QA/Audit/prepare_village_icons_ue.py'
    try {
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($log))
        & "$ProjectRoot/Tools/Build/Invoke-UEPython.ps1" -EngineRoot $EngineRoot -ScriptPath $scriptPath -OutputPath $log -Options @('-NullRHI','-stdout','-FullStdOutLogOutput')
        if (!$? -or $LASTEXITCODE -ne 0 -or ![IO.File]::Exists([IO.Path]::ChangeExtension($log,'json'))) {
            throw "Village UI preparation failed. No Cook started. See $log"
        }
    } finally {
        $env:FPSGAME_VILLAGE_ICON_SCOPE=$previousScope
    }
}

# The plan and cook receipts below belong to the exclusive Package ticket.
function New-FpsQACookPlan([string]$ProjectRoot,[string]$EngineRoot,[string]$ScopeId) {
    $python=Join-Path $EngineRoot 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
    $path=Join-Path $ProjectRoot "Saved/BuildPackage/Scope/$ScopeId"
    $tool=Join-Path $ProjectRoot 'Tools/Build/QA/Audit/prepare_scope.py'
    $art=Join-Path $ProjectRoot "Saved/BuildPackage/village-icons-$ScopeId.json"
    & $python -B -X utf8 $tool --plan $path --village-receipt $art | Out-Host
    if ($LASTEXITCODE -ne 0 -or ![IO.File]::Exists("$path/plan.txt")) { throw 'QA planning failed before Cook.' }
}

function Confirm-FpsQACookScope([string]$Folder,[string]$ScopeId) {
    $plan=[IO.File]::ReadAllLines("$Folder/plan.txt")
    $report=[IO.File]::ReadAllLines("$Folder/applied.txt")
    if (!$report.Length -or $report[0] -cne "# $ScopeId") {
        throw 'Mismatched QA cook scope receipt. A current FPSGAMEEditor build is required.'
    }
    $kept=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($line in [IO.File]::ReadLines("$Folder/ReferencedSet.txt")) { [void]$kept.Add($line.Trim()) }
    $planned=@{}
    $missing=@()
    $unexpected=@()
    $actual=@()
    $pins=0
    foreach ($line in $plan) {
        if ($line.StartsWith('+')) {
            $pins++
            $name=$line.Substring(1)
            if (!$kept.Contains($name)) { $missing += $name }
        } elseif ($line.StartsWith('-')) {
            $cells=$line.Substring(1).Split([char]9)
            $planned[$cells[1]]=[long]$cells[0]
        }
    }
    foreach ($line in $report | Select-Object -Skip 1) {
        if (!$planned.ContainsKey($line)) { $unexpected += $line }
        elseif (!$kept.Contains($line)) { $actual += $line }
    }
    [ordered]@{
        scope=$ScopeId; required=$pins; missing=$missing; unapproved=$unexpected
        candidates=$planned.Count; applied=$report.Length-1; absent_from_referenced_set=$actual.Count
        source_bytes=($actual | ForEach-Object { $planned[$_] } | Measure-Object -Sum).Sum
    } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$Folder/scope-summary.json" -Encoding UTF8
    if (!$pins -or $missing.Count -or $unexpected.Count) {
        throw "Missing dynamic packages or unapproved exclusions. See $Folder/scope-summary.json"
    }
}
