# Project-level admission and read-only diagnostics for the Editor output files.
# All handles are short lived. Never keep an output open while the linker is running.
# Cache only a validated path list, never an occupancy result. Refresh when
# UBT publishes a new receipt. Keep the core paths if metadata is unavailable.
$script:fpsOutputCatalog33=$null
function Get-FpsProjectDlls {
    $target=[IO.FileInfo]::new("$fpsV2Root/Binaries/Win64/FPSGAMEEditor.target")
    if (!$target.Exists) {return}
    $stamp="$($target.Length)|$($target.LastWriteTimeUtc.Ticks)"
    if ($script:fpsOutputCatalog33.Stamp -eq $stamp) {return $script:fpsOutputCatalog33.Paths}
    try {
        $doc=[IO.File]::ReadAllText($target.FullName)|ConvertFrom-Json
        if ($doc.TargetName -ne 'FPSGAMEEditor' -or $doc.Platform -ne 'Win64' -or $doc.Configuration -ne 'Development') {return}
        $paths=@(foreach ($item in $doc.BuildProducts) {
            $entry=([string]$item.Path).Replace('\','/')
            if ($entry -match '^\$\(ProjectDir\)/((?:Plugins/(?:[\w-][\w.-]*/)+)?Binaries/Win64/UnrealEditor-[\w.-]+\.dll)$' -and !$entry.Contains('..')) {
                $Matches[1]
            }
        })
        if ($paths -notcontains 'Binaries/Win64/UnrealEditor-FPSGAME.dll') {return}
        $script:fpsOutputCatalog33=@{Stamp=$stamp;Paths=$paths}
        return $paths
    } catch {Write-Verbose "Output catalog unavailable: $_"}
}
function Get-FpsEditorOutputBlocker {
    $outputs=@(
        'Binaries/Win64/UnrealEditor-FPSGAME.dll',
        'Binaries/Win64/UnrealEditor-FPSGameStreaming.dll',
        'Binaries/Win64/UnrealEditor-ResidentHairStencil.dll',
        'Plugins/ColdSteelNet/Binaries/Win64/UnrealEditor-ColdSteelNet.dll'
    )
    $outputs+=@(Get-FpsProjectDlls)
    foreach ($relative in ($outputs | Sort-Object -Unique)) {
        $file=Join-Path $fpsV2Root $relative
        if (![IO.File]::Exists($file)) {continue}
        try {
            # The operating system rejects write access to a mapped image. Don't write any bytes.
            $probe=[IO.File]::Open($file,[IO.FileMode]::Open,[IO.FileAccess]::Write,
                ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            $probe.Dispose()
        } catch [IO.FileNotFoundException] {continue}
        catch [IO.IOException] {
            $err=$_.Exception.HResult -band 65535
            if ($err -notin 32,33,1224) {throw}
            [IO.Path]::GetFileName($file)
        }
    }
}

function Read-FpsBuildLog([string]$Path,[switch]$Tail) {
    # UBT keeps write access through its entire run, including when the DLL link fails.
    $handle=$null;$reader=$null
    try {
        $handle=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,
            ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        $tailOnly=$Tail -and $handle.Length -gt 256KB
        if ($tailOnly) {[void]$handle.Seek(-256KB,[IO.SeekOrigin]::End)}
        $reader=[IO.StreamReader]::new($handle,[Text.Encoding]::UTF8,$true)
        if ($tailOnly) {[void]$reader.ReadLine()}
        while ($null -ne ($line=$reader.ReadLine())) {$line}
    } finally {
        if ($reader) {$reader.Dispose()} elseif ($handle) {$handle.Dispose()}
    }
}

. "$PSScriptRoot/QAPlay.ps1"
function Get-FpsExternalUE([int]$OwnerId) {
    # Only inspect UE and its parent chain. A legitimate child can be several processes deep.
    $query="Name='UnrealEditor-Cmd.exe' OR Name='UnrealEditor.exe' OR Name='FPSGAME.exe'"
    foreach ($proc in Get-CimInstance Win32_Process -Filter $query -ErrorAction Stop) {
        if (Test-FpsCurrentQAProcess $proc) {continue}
        $line=[string]$proc.CommandLine
        if ($proc.Name -ne 'FPSGAME.exe' -and $line -and $line -notmatch 'FPSGAME\.uproject|[\\/]FPS3D[\\/]|[\\/]FPSGAMEData[\\/]|(?:^|[=" \t])FPSGAME(?:[" \t]|$)') {continue}
        $caller=[int]$proc.ParentProcessId
        for ($level=0; $level -lt 16 -and $caller -and $caller -ne $OwnerId; $level++) {
            $caller=[int](Get-CimInstance Win32_Process -Filter "ProcessId=$caller" -ErrorAction Stop).ParentProcessId
        }
        if ($OwnerId -and $caller -eq $OwnerId) {continue}
        $script=''
        if ($line -match '(?i)-script="?([^"\r\n]+?\.py)(?=["\s]|$)') {$script=$Matches[1]}
        [pscustomobject]@{Name=$proc.Name;ProcessId=$proc.ProcessId;Parent=$proc.ParentProcessId
            Started=$proc.CreationDate;Script=$script}
    }
}
