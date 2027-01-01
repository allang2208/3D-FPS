# Recognition is deliberately local. Only the two shipped Win64 paths under the
# signed Current installation can be treated as a player instead of a developer.
$script:fpsQAImages=@{}
function Test-FpsCurrentQAProcess($ProcessInfo) {
    if (!$ProcessInfo -or $ProcessInfo.Name -ine 'FPSGAME.exe') {return $false}
    $base='F:\FPSGAMEData\Builds\QA\Current\Windows'
    $image=[string]$ProcessInfo.ExecutablePath
    $line=[string]$ProcessInfo.CommandLine
    if (!$line -or !$ProcessInfo.CreationDate -or
        $line -match '(?i)\.uproject\b|(?:^|[\s"])[-/](?:editor|gameproject|project|projectdir|basedir|enginedir|run|server|gameini|userdir|savedir|pakdir|pak|filehostip)(?:[=\s"]|$)') {return $false}
    $rel=if ($image -ieq "$base\FPSGAME.exe") {'FPSGAME.exe'}
        elseif ($image -ieq "$base\FPSGAME\Binaries\Win64\FPSGAME.exe") {'FPSGAME/Binaries/Win64/FPSGAME.exe'}
        else {return $false}
    try {
        # Common.ps1 enables strict mode; keep its scope local to the check.
        . "$PSScriptRoot/QA/Common.ps1"
        $root=Get-QAPath 'F:\' 'FPSGAMEData/Builds/QA'
        $game=Get-QAPath $root 'Current/Windows'
        $publisher=Get-QAPath $root 'Publisher.xml'
        $manifest=Get-QAPath $game 'version.json'
        $marker=Get-QAPath $game $qaMarker
        $gate=Get-QAPath $game $qaGate
        $exe=Get-QAPath $game $rel
        if ([IO.Directory]::Exists((Get-QAPath $game 'QAUpdater/Active')) -or
            [IO.FileInfo]::new($manifest).Length -gt 4MB -or [IO.FileInfo]::new($publisher).Length -gt 16KB -or
            [IO.FileInfo]::new($marker).Length -gt 127 -or [IO.FileInfo]::new($gate).Length -ne 1 -or
            [IO.File]::ReadAllText($gate) -cne '1') {return $false}
        $info=Get-Item -LiteralPath $exe -Force -ErrorAction Stop
        if ($info.LinkType -or $info.FullName -ine $image) {return $false}
        # Recheck the session, paths and small metadata every time. Hash the
        # mapped binary only once for this PID, creation time and release.
        $identity=Get-QAHash $publisher
        if ($identity -ne (Get-QAHash (Get-QAPath $game 'QAUpdater/Publisher.xml'))) {return $false}
        $stamp=@($ProcessInfo.ProcessId,([datetime]$ProcessInfo.CreationDate).ToUniversalTime().Ticks,
            $identity,(Get-QAHash $manifest),(Get-QAHash $marker),$info.Length,$info.LastWriteTimeUtc.Ticks) -join '|'
        if ($script:fpsQAImages[$image] -ceq $stamp) {return $true}
        $key=Get-QAPublicKey $publisher
        try { $version=Read-QAVersion $manifest $key } finally { $key.Dispose() }
        Assert-QAIdentity $game $version
        $entry=@($version.Files | Where-Object Path -ceq $rel)
        if ($entry.Count -ne 1 -or $info.Length -ne $entry[0].Size) {return $false}
        Assert-QAHash $exe $entry[0].Hash
        $script:fpsQAImages[$image]=$stamp
        return $true
    } catch {
        Write-Verbose "Current QA could not be verified. Keeping the process blocker: $_"
        return $false
    }
}

function Get-FpsQAPlayBudget([switch]$Render) {
    if (!(Get-Process -Name FPSGAME -ErrorAction SilentlyContinue)) {return}
    $games=@(Get-CimInstance Win32_Process -Filter "Name='FPSGAME.exe'" -ErrorAction Stop |
        Where-Object {Test-FpsCurrentQAProcess $_})
    if (!$games.Count) {return}
    $cpu=$null
    $disk=$null
    $vram=$null
    try {
        $processor=Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction Stop
        if ($null -ne $processor.PercentProcessorTime) {$cpu=[int]$processor.PercentProcessorTime}
        $drive=Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk -Filter "Name='_Total'" -ErrorAction Stop
        if ($null -ne $drive.CurrentDiskQueueLength) {$disk=[int]$drive.CurrentDiskQueueLength}
    } catch {Write-Verbose 'Falling back to a small QA worker budget.'}
    if ($Render) {
        $tool=Get-Command nvidia-smi.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($tool) {
            try {
                $free=& $tool.Source --query-gpu=memory.free --format=csv,noheader,nounits 2>$null | Select-Object -First 1
                if ("$free".Trim() -match '^\d+$') {$vram=[int]$free}
            } catch {Write-Verbose 'No VRAM sample. Keep the normal review guards.'}
        }
    }
    # The bootstrap and its child are a single load category. Reserve at least
    # half the logical processors for the foreground game and other sessions.
    $cap=if ($null -eq $cpu -or $null -eq $disk) {2}
        elseif ($cpu -ge 90 -or $disk -ge 8) {1}
        elseif ($cpu -ge 70 -or $disk -ge 4) {2}
        elseif ($cpu -ge 45) {4} else {6}
    $cap=[math]::Min([int]$cap,[int][math]::Max(1,[math]::Floor([Environment]::ProcessorCount/2.0)))
    [pscustomobject]@{Pids=@($games.ProcessId);Cpu=$cpu;DiskQueue=$disk;FreeVRAM=$vram;MaxActions=$cap}
}

function Get-FpsQAPlayDelay($Samples,[int]$Ram,[int]$Commit) {
    foreach ($s in $Samples) {
        if (!$s.QAPlay) {continue}
        if ($s.AvailableMB -lt $Ram+1024 -or $s.CommitFreeMB -lt $Commit+2048) {
            return "Waiting for QA play memory headroom (RAM $($Ram+1024) MB, commit $($Commit+2048) MB)"
        }
        if ($null -ne $s.QAPlay.FreeVRAM -and $s.QAPlay.FreeVRAM -lt 2048) {
            return 'Waiting for QA play VRAM (2048 MiB free for rendering)'
        }
    }
}
