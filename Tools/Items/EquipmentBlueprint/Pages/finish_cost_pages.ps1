# One batch only. Wake on a local PIE shutdown or editor exit, never interrupt the editor.
param([int]$Minutes=45)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$batch=Join-Path $project 'Work/EquipmentBlueprint/MetalOnly'
[IO.Directory]::CreateDirectory($batch) | Out-Null
$status=Join-Path $batch 'after-pie.status'
$log=Join-Path $project 'Saved/Logs/FPSGAME.log'
$stopAt=(Get-Date).AddMinutes($Minutes)
$script=Join-Path $PSScriptRoot 'update_cost_pages.ps1'
function Write-FolioStatus([string]$Text) {
    Add-Content -LiteralPath $status -Value ("{0:yyyy-MM-dd HH:mm:ss} {1}" -f (Get-Date),$Text) -Encoding utf8
}
function Invoke-QueuedFolioUpdate {
    try {
        & $script | ForEach-Object { Write-FolioStatus $_ }
        Write-FolioStatus 'All ten pages saved.'
        return $true
    } catch {
        if ($_.Exception.Message -match 'See (.*\.log\.json)$') {
            $path=$Matches[1]
            if ((Get-Content -Raw -LiteralPath $path -Encoding utf8) -match 'Active PIE: no packages written') {
                Write-FolioStatus 'PIE active. Waiting for play to end.'
                return $false
            }
        }
        throw
    }
}
$guard=[Threading.Mutex]::new($false,'Local\FPSGAME-FolioMetalOnly-20261215')
$acquired=$false
try {
    try {$acquired=$guard.WaitOne(0)} catch [Threading.AbandonedMutexException] {$acquired=$true}
    if (!$acquired) {throw 'This batch already has an active publisher'}
    $current=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object { $_.CommandLine -match 'FPSGAME.uproject' } | Select-Object -First 1
    $editor=if ($current) { Get-Process -Id $current.ProcessId -ErrorAction SilentlyContinue }
    $position=if(Test-Path -LiteralPath $log) {(Get-Item -LiteralPath $log).Length} else {0}
    Write-FolioStatus 'Started the one-off folio update.'
    if (Invoke-QueuedFolioUpdate) {return}
    $carry=''
    while ((Get-Date) -lt $stopAt) {
        if (!$editor -or $editor.HasExited) {
            Start-Sleep -Seconds 2
            if (Invoke-QueuedFolioUpdate) {return}
            throw 'Editor session has changed; left the new session untouched'
        }
        if (Test-Path -LiteralPath $log) {
            $stream=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try {
                if ($stream.Length -lt $position) { $position=0; $carry='' }
                $stream.Position=$position
                $reader=[IO.StreamReader]::new($stream,[Text.Encoding]::UTF8)
                $chunk=$carry+$reader.ReadToEnd()
                $position=$stream.Position
                $reader.Dispose()
            } finally {$stream.Dispose()}
            if ($chunk -match 'LogPlayLevel: Display: Shutting down PIE online subsystems') {
                $carry=''
                if (Invoke-QueuedFolioUpdate) {return}
            } else {
                $carry=$chunk.Substring([Math]::Max(0,$chunk.Length-60))
            }
        }
        Start-Sleep -Milliseconds 350
    }
    Write-FolioStatus 'Timed out without interrupting PIE.'
    throw 'Editor is still playing'
} catch { Write-FolioStatus $_.Exception.Message; throw }
finally {
    if ($acquired) {$guard.ReleaseMutex()}
    $guard.Dispose()
}
