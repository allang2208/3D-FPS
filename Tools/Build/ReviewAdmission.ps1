# Known legacy launchers can submit resource requirements without being edited
# while their older invocations are waiting. No script is loaded from a ticket.
function Get-FpsReviewProfile([string]$Path,$Options) {
    $dir=[IO.Path]::GetFullPath("$fpsV2Root/SourceAssets/BareSkinV10_20261226/ActionAudit/Closeout12")
    if ($Path -eq (Join-Path $dir 'read_meshes.ps1')) {
        return @{Ram=8497;Commit=23926;Gpu=0;Auto=$false}
    }
    if ($Path -ne (Join-Path $dir 'run.ps1')) {return}
    if ($Options['Surface']) {return @{Ram=8008;Commit=23438;Gpu=2750;Auto=$false}}
    $single=(!$Options['Dedicated'] -and $env:ARM_GUEST_RHI -eq '1')
    $cpu=$env:ARM_NET_CPU -eq '1'
    if ($single) {
        return @{Ram=10157;Commit=27149;Gpu=if ($cpu) {0} else {4150};Auto=$false}
    }
    if ($cpu) {return @{Ram=7325;Commit=22071;Gpu=0;Auto=$false}}
    if ($Options['Dedicated']) {return @{Ram=13379;Commit=31250;Gpu=4150;Auto=$false}}
    if ($env:ARM_BOTH_RHI -eq '1') {return @{Ram=13379;Commit=31250;Gpu=8000;Auto=$false}}
    # The existing launcher can select one GPU guest only with an actual VRAM reading.
    return @{Ram=10547;Commit=29297;Gpu=4550;Auto=$true}
}

function Get-FpsReviewDelay($Profile,$Sample) {
    if (!$Profile -or !$Profile.Gpu) {return}
    $free=$null
    $tool=Get-Command nvidia-smi.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($tool) {
        try {
            $line=& $tool.Source --query-gpu=memory.free --format=csv,noheader,nounits 2>$null | Select-Object -First 1
            if ("$line".Trim() -match '^\d+$') {$free=[int]$line}
        } catch {Write-Verbose 'No VRAM sample available.'}
    }
    if ($null -ne $free -and $free -lt $Profile.Gpu) {
        return "Waiting for VRAM ($free MiB free, $($Profile.Gpu) MiB required)"
    }
    if ($Profile.Auto -and ($null -eq $free -or ($free -ge 8000 -and $Sample.AvailableMB -ge 13379)) -and
        ($Sample.AvailableMB -lt 13379 -or $Sample.CommitFreeMB -lt 31250)) {
        return 'Waiting for full two-peer memory headroom'
    }
}
