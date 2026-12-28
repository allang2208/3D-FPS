# Run a single synchronous native invocation or a complete host/client group.
# Script parameters stay in the submitting process; no work is loaded from queue files.
[CmdletBinding(DefaultParameterSetName='Script')]
param(
    [Parameter(Mandatory,ParameterSetName='Stages')][hashtable[]]$Stages,
    [Parameter(ParameterSetName='Stages')][string[]]$Inputs=@(),
    [Parameter(ParameterSetName='Stages')][switch]$PlanOnly,
    [Parameter(ParameterSetName='Script')][string]$Series,
    [Parameter(ParameterSetName='Script')][string]$Stage,
    [Parameter(Mandatory,ParameterSetName='Script')][string]$ScriptPath,
    [Parameter(ParameterSetName='Script')][System.Collections.IDictionary]$Parameters=@{},
    [Parameter(ParameterSetName='Script')][object[]]$Remaining=@(),
    [Parameter(Mandatory,ParameterSetName='Program')][string]$Program,
    [Parameter(ParameterSetName='Program')][string[]]$ArgumentList=@(),
    [Parameter(Mandatory,ParameterSetName='Python')][switch]$PythonRequest,
    [Parameter(Mandatory,ParameterSetName='Block')][scriptblock]$Operation,
    [ValidateSet('Native','Review','Commandlet','Package')][string]$Kind='Commandlet',
    [string]$Label,
    [switch]$AssetMutex,
    [ValidateRange(1,1440)][int]$WaitMinutes=120,
    [ValidateRange(4096,131072)][int]$RequiredMB=8192,
    [ValidateRange(1,64)][int]$MaxActions=16,
    [ValidateRange(0,1048576)][int]$RequiredCommitMB=0,
    [Parameter(ParameterSetName='Script')][hashtable]$InputHashes=@{},
    [Parameter(ParameterSetName='Script')][hashtable]$CaptureHashes=@{}
)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
$submitMode=$PSCmdlet.ParameterSetName
$outputStream=$PSCmdlet
if ($submitMode -eq 'Stages') {
    if ($PSBoundParameters.ContainsKey('Kind') -or $PSBoundParameters.ContainsKey('Label')) {
        throw 'Specify Kind and Label on each individual stage.'
    }
    $limits=@{}
    foreach ($field in 'MaxActions','WaitMinutes','RequiredMB','RequiredCommitMB','AssetMutex') {
        if ($PSBoundParameters.ContainsKey($field)) {$limits[$field]=$PSBoundParameters[$field]}
    }
    & "$PSScriptRoot/Invoke-QueuedStages.ps1" -Stages $Stages -Inputs $Inputs -Limits $limits -PlanOnly:$PlanOnly
    return
}
if ($submitMode -eq 'Python') {
    $payload=$env:FPSGAME_QUEUE_PY_REQUEST | ConvertFrom-Json
    $env:FPSGAME_QUEUE_PY_REQUEST=$null
    $Program=$payload.Python
    $ArgumentList=@($payload.Arguments)
    $env:FPSGAME_QUEUE_PY_CHILD=$payload.Arguments[2]
    if ([IO.Path]::GetFileName($Program) -notmatch '^python(w|3(\.\d+)?)?\.exe$') {throw 'Expected a local Python interpreter.'}
}
if ($submitMode -eq 'Script') {
    $ScriptPath=(Get-Item -LiteralPath $ScriptPath).FullName
    if ([IO.Path]::GetExtension($ScriptPath) -ne '.ps1') {throw 'Use -Program for non-PowerShell launchers.'}
    if (!$Label) {$Label=$ScriptPath}
    # A script name never grants permission to run outside the queue.
    # Legacy callers of a whole driver need its strongest resource limits.
    $root34=[IO.Path]::GetFullPath("$fpsV2Root/SourceAssets/BareSkinV10_20261226/ActionAudit")
    $publication34=@((Join-Path $root34 'Closeout12/revise.ps1'),(Join-Path $root34 'Closeout12/fix.ps1'))
    $topology34=@((Join-Path $root34 'Topology11/make.ps1'),(Join-Path $root34 'Topology11/produce.ps1'))
    $stock34=(Join-Path $root34 'Closeout12/stock_pair.ps1')
    if ($ScriptPath -in $publication34 -or $ScriptPath -in $topology34 -or $ScriptPath -eq $stock34) {
        if ($Kind -ne 'Commandlet') {throw 'A complete production driver requires a Commandlet window.'}
        $RequiredMB=[Math]::Max(12000,$RequiredMB)
        $RequiredCommitMB=[Math]::Max(24000,$RequiredCommitMB)
        if ($ScriptPath -in $publication34) {$AssetMutex=$true}
        if ($ScriptPath -in $topology34) {
            $RequiredMB=[Math]::Max(14336,$RequiredMB)
            $MaxActions=[Math]::Min(12,$MaxActions)
        }
        if (!$InputHashes.ContainsKey($ScriptPath)) {
            $InputHashes[$ScriptPath]=(Get-FileHash -LiteralPath $ScriptPath -Algorithm SHA256 -ErrorAction Stop).Hash
        }
    }
} elseif (!$Label) {
    $Label=if ($Operation) {'Foreground operation'} else {[IO.Path]::GetFileName($Program)}
}
$reviewProfile=$null
if ($Kind -eq 'Review' -and $submitMode -eq 'Script') {
    . "$PSScriptRoot/ReviewAdmission.ps1"
    $reviewProfile=Get-FpsReviewProfile $ScriptPath $Parameters
    if ($reviewProfile) {
        $RequiredMB=[Math]::Max($RequiredMB,[int]$reviewProfile.Ram)
        $RequiredCommitMB=[Math]::Max($RequiredCommitMB,[int]$reviewProfile.Commit)
        if ($Parameters['Run']) {$Label+=" [$($Parameters['Run'])]"}
    }
}
$taskLabel=$Label
$taskReceipt=Invoke-FpsV3Queue -Stage $Stage -Series $Series -ReviewProfile $reviewProfile -Kind $Kind -Key "Task|$taskLabel" -Label $taskLabel -MergeSeconds 0 -WaitMinutes $WaitMinutes -RequiredMB $RequiredMB -RequiredCommitMB $RequiredCommitMB -MaxActions $MaxActions -AllEditors -WaitForEditor -AssetMutex:$AssetMutex -Work {
    param($admission)
    $global:LASTEXITCODE=0
    if ($submitMode -eq 'Script') {
        # Fingerprints are local to this synchronous caller. They are not read from tickets.
        foreach ($inputFile in $InputHashes.Keys) {
            if ((Get-FileHash -LiteralPath $inputFile -Algorithm SHA256 -ErrorAction Stop).Hash -cne $InputHashes[$inputFile]) {
                throw "Stage input changed while waiting: $inputFile"
            }
        }
        & $ScriptPath @Parameters @Remaining | ForEach-Object {$outputStream.WriteObject($_)}
        if (!$LASTEXITCODE) {
            foreach ($outputFile in @($CaptureHashes.Keys)) {
                $stamp=(Get-FileHash -LiteralPath $outputFile -Algorithm SHA256 -ErrorAction Stop).Hash
                if (!$stamp) {throw "Missing handoff: $outputFile"}
                if ($InputHashes.ContainsKey($outputFile) -and $stamp -cne $InputHashes[$outputFile]) {
                    throw "Protected input changed during stage: $outputFile"
                }
                $CaptureHashes[$outputFile]=$stamp
            }
        }
    } elseif ($submitMode -eq 'Block') {
        & $Operation $admission | ForEach-Object {$outputStream.WriteObject($_)}
    } else {
        $launchArguments=$ArgumentList
        if ($Kind -eq 'Native' -and [IO.Path]::GetFileName($Program) -in 'Build.bat','UnrealBuildTool.exe') {
            $limit=[int]$admission.Workers
            foreach ($option in $ArgumentList) {
                if ($option -match '^-MaxParallelActions=(\d+)$' -and [int]$Matches[1] -gt 0) {
                    $limit=[Math]::Min($limit,[int]$Matches[1])
                }
            }
            $launchArguments=@($ArgumentList | Where-Object {$_ -notmatch '^-MaxParallelActions='}) + @("-MaxParallelActions=$limit")
            if ($launchArguments -notcontains '-WaitMutex') {$launchArguments+='-WaitMutex'}
        }
        & $Program @launchArguments | ForEach-Object {$outputStream.WriteObject($_)}
    }
    $nativeExit=$LASTEXITCODE
    $taskState=if ($nativeExit -eq 0) {'Succeeded'} else {'TaskFailed'}
    $diagnostic=if ($nativeExit -ne 0) {"$taskLabel returned $nativeExit. See the task's original console or log."} else {''}
    return [ordered]@{State=$taskState;ExitCode=$nativeExit;Detail=$diagnostic;Label=$taskLabel}
}
if ($taskReceipt.Detail) {Write-Warning $taskReceipt.Detail}
if ($taskReceipt.State -in 'Blocked','TimedOut','WorkerError','Abandoned') {
    throw "Queue $($taskReceipt.State) for $taskLabel. $($taskReceipt.Detail)"
}
exit $taskReceipt.ExitCode
