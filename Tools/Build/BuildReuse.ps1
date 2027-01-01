# Reuse is confined to ordinary full Editor builds. It never authorizes a UE process,
# a side-effecting task, a module-only build or a different target.
function Get-FpsV32FileHash([string]$Path) {
    $stream=$null
    $sha=[Security.Cryptography.SHA256]::Create()
    try {
        $stream=[IO.File]::Open($Path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')
    } finally {
        if ($stream) {$stream.Dispose()}
        $sha.Dispose()
    }
}

function Get-FpsV32Recipe([string]$Root,[string]$Engine,[bool]$NeedsPort) {
    # Scheduling switches (CPU ceiling, waiting for an editor) do not describe the output.
    # Keep the asset lock class distinct. Only the digest is written to a ticket.
    $engineDir=[IO.Path]::GetFullPath((Join-Path $Engine 'Engine'))
    $parts=[Collections.Generic.List[string]]::new()
    $parts.Add("V3.5|$Root|$engineDir|FPSGAMEEditor|Win64|Development|Full|port=$NeedsPort")
    foreach ($file in @(
        "$engineDir/Build/BatchFiles/Build.bat","$engineDir/Build/Build.version",
        "$engineDir/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll",
        "$engineDir/Binaries/Win64/UnrealEditor.modules",
        "$engineDir/Saved/UnrealBuildTool/BuildConfiguration.xml",
        "$env:ProgramData/Unreal Engine/UnrealBuildTool/BuildConfiguration.xml",
        "$env:LOCALAPPDATA/Unreal Engine/UnrealBuildTool/BuildConfiguration.xml",
        "$env:APPDATA/Unreal Engine/UnrealBuildTool/BuildConfiguration.xml",
        "$([Environment]::GetFolderPath('MyDocuments'))/Unreal Engine/UnrealBuildTool/BuildConfiguration.xml",
        "$Root/Saved/UnrealBuildTool/BuildConfiguration.xml",
        "$Root/Tools/Build/Build-Editor.ps1","$Root/Tools/Build/BuildInputs.ps1","$Root/Tools/Build/BuildReuse.ps1",
        "$Root/Tools/Build/QueueV3.ps1","$Root/Tools/Build/BuildAdmission.ps1","$Root/Tools/Build/QAPlay.ps1"
    )) {
        if ([IO.File]::Exists($file)) {$parts.Add("$file|$(Get-FpsV32FileHash $file)")}
        elseif ($file -match '(Build\.bat|Build\.version|UnrealBuildTool\.dll|UnrealEditor\.modules)$') {return ''}
        else {$parts.Add("$file|missing")}
    }
    foreach ($entry in [Environment]::GetEnvironmentVariables().GetEnumerator()) {
        if ($entry.Key -match '^(?:UnrealBuildTool_|UE_SDKS_ROOT|VCTools|WindowsSDK|VCINSTALLDIR|VSINSTALLDIR|INCLUDE$|LIB$|CL$|_CL_$|LINK$|LIBPATH$)') {
            $parts.Add("$($entry.Key)=$($entry.Value)")
        }
    }
    return Get-FpsBuildDigest $parts.ToArray()
}

function Get-FpsV32Products([string]$Root) {
    # Derive the product list from the local UBT receipt, never from an offered path.
    $bin=Join-Path $Root 'Binaries/Win64'
    $target=Join-Path $bin 'FPSGAMEEditor.target'
    $targetHash=Get-FpsV32FileHash $target
    $metadata=[IO.File]::ReadAllText($target)|ConvertFrom-Json
    if ($metadata.TargetName -cne 'FPSGAMEEditor' -or $metadata.Configuration -cne 'Development' -or
        $metadata.TargetType -cne 'Editor' -or $metadata.Platform -cne 'Win64' -or !$metadata.Version.BuildId -or
        [IO.Path]::GetFullPath((Join-Path $bin $metadata.Project)) -ne [IO.Path]::GetFullPath("$Root/FPSGAME.uproject")) {return}
    $parts=[Collections.Generic.List[string]]::new()
    $parts.Add($targetHash)
    $main='';$table=$false
    $productSet=@{}
    foreach ($product in $metadata.BuildProducts) {
        $rel=([string]$product.Path).Replace('\','/')
        if ($rel.StartsWith('$(EngineDir)/')) {continue}
        if (!$rel.StartsWith('$(ProjectDir)/')) {return}
        $rel=$rel.Substring('$(ProjectDir)/'.Length)
        if ($rel -notmatch '^(?:Plugins/[\w.-]+/)?Binaries/Win64/[\w.-]+$' -or $rel.Contains('..')) {return}
        $file=[IO.FileInfo]::new((Join-Path $Root $rel))
        if (!$file.Exists -or $file.Length -le 0) {return}
        $stamp="$rel|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)"
        $digest=''
        # Debug symbols can approach a gigabyte. Their presence, time and length are
        # checked; all loadable binaries and module manifests are hashed byte for byte.
        if ($file.Extension -ne '.pdb') {$digest=Get-FpsV32FileHash $file.FullName}
        if ($rel -eq 'Binaries/Win64/UnrealEditor-FPSGAME.dll') {$main=$digest}
        if ($file.Extension -eq '.modules') {
            $modules=[IO.File]::ReadAllText($file.FullName)|ConvertFrom-Json
            if ($modules.BuildId -ne $metadata.Version.BuildId) {return}
            if ($rel -eq 'Binaries/Win64/UnrealEditor.modules') {
                $table=$modules.Modules.FPSGAME -eq 'UnrealEditor-FPSGAME.dll'
            }
        }
        $parts.Add("$stamp|$digest")
        $productSet[$rel]=$stamp
    }
    if (!$main -or !$table -or !$productSet.ContainsKey('Binaries/Win64/UnrealEditor-FPSGAME.pdb')) {return}
    foreach ($rel in $productSet.Keys) {
        $file=[IO.FileInfo]::new((Join-Path $Root $rel))
        if (!$file.Exists -or $productSet[$rel] -ne "$rel|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)") {return}
    }
    if ($targetHash -ne (Get-FpsV32FileHash $target)) {return}
    return [pscustomobject]@{Digest=(Get-FpsBuildDigest $parts.ToArray());ModuleSHA256=$main
        BuildId=$metadata.Version.BuildId;Count=$productSet.Count;TargetSHA256=$targetHash}
}

# A very short cross-wave opportunity. Inspect only the latest real work,
# with the shared execution lock held. The age is never reset by a reuse.
# File order by request id is not admission order after a review yielded.
function Get-FpsV33RecentSource($Job) {
    $floor=[datetime]::UtcNow.AddSeconds(-60)
    $batches=[IO.DirectoryInfo]::new("$fpsV2Queue/Batches")
    $recent=@($batches.EnumerateFiles('*.json') | Where-Object {
        $_.BaseName -ne $Job.Id -and $_.BaseName -match '^\d{19}-[a-f0-9]{32}$'
    } | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 12)
    foreach ($file in $recent) {
        $step=[IO.File]::ReadAllText($file.FullName)|ConvertFrom-Json
        if ($step.Id -ne $file.BaseName -or $step.Revision -ne '3.5') {return}
        if ($step.Kind -eq 'Review' -and !$step.AssetMutex) {continue}
        if ($step.Kind -ne 'Editor' -or $step.ReuseKey -cne $Job.ReuseKey) {return}
        $path="$fpsV2Queue/Results/$($step.Id).json"
        if (![IO.File]::Exists($path)) {return}
        $r=[IO.File]::ReadAllText($path)|ConvertFrom-Json
        if ($r.State -ne 'Succeeded' -or $r.ExitCode -ne 0 -or ([datetime]$r.EndedUtc).ToUniversalTime() -lt $floor) {return}
        if (!$r.Reused) {return $step.Id}
        if ($r.ReuseMode -eq 'Recent') {return $r.ReusedFrom}
        return
    }
}

function Get-FpsV32ReuseCandidate($Job,$Snapshot,[string]$Recipe) {
    if (!$Recipe -or !$Snapshot.NativeDigest -or !$Job.ReuseKey -or $Job.ReuseKey -cne $Recipe) {return}
    $offer="$fpsV2Queue/Offers35/$($Job.Id).json"
    $offered=[IO.File]::Exists($offer)
    if ($offered) {$source=([IO.File]::ReadAllText($offer)|ConvertFrom-Json).Producer}
    else {$source=Get-FpsV33RecentSource $Job}
    # An empty pipeline is AutomationNull. Check explicitly before constructing a path.
    if ([string]::IsNullOrWhiteSpace([string]$source)) {return}
    if ($source -isnot [string] -or $source -notmatch '^\d{19}-[a-f0-9]{32}$' -or $source -eq $Job.Id) {return}
    $origin=[IO.File]::ReadAllText("$fpsV2Queue/Results/$source.json")|ConvertFrom-Json
    if ($origin.Batch -ne $source -or $origin.RequestId -ne $source -or $origin.Revision -ne '3.5' -or $origin.Kind -ne 'Editor' -or
        $origin.State -ne 'Succeeded' -or $origin.ExitCode -ne 0 -or $origin.NativeExitCode -ne 0 -or
        !$origin.NativeDigest -or !$origin.Products.ModuleSHA256 -or !$origin.Products.BuildId -or
        !$origin.ReportedSuccess -or $origin.Reused -or $origin.ModuleOnly -or $origin.SourcesChanged -or !$origin.Products.Digest -or
        $origin.ReuseKey -cne $Recipe -or $origin.InputsBefore -cne $origin.InputsAfter -or
        $origin.GraphBefore -cne $origin.GraphAfter -or $origin.InputsAfter -cne $Snapshot.Inputs -or $origin.GraphBefore -cne $Snapshot.Graph -or
        $origin.NativeDigest -cne $Snapshot.NativeDigest) {return}
    $end=([datetime]$origin.EndedUtc).ToUniversalTime()
    if ($end -gt [datetime]::UtcNow) {return}
    if ($offered) {
        foreach ($member in $Job.Requests) {
            if ($origin.Audience -notcontains $member -or [long]$member.Substring(0,19) -gt $end.Ticks) {return}
        }
    } elseif (([datetime]::UtcNow-$end).TotalSeconds -gt 60) {return}
    $latest=Get-FpsV32Products $fpsV2Root
    if (!$latest -or $latest.Digest -cne $origin.Products.Digest) {return}
    if ((Get-FpsBuildInputs $fpsV2Root).Inputs -cne $Snapshot.Inputs) {return}
    if (!$offered -and ([datetime]::UtcNow-$end).TotalSeconds -gt 60) {return}
    return $origin
}

function New-FpsV32SharedResult($Origin,[string]$Consumer,[string]$PathKind) {
    # Preserve the public success contract, but never pretend this was a new link.
    return [ordered]@{State='Succeeded';ExitCode=0;Detail='';Reused=$true;ReuseMode=$PathKind;ProofStatus='Shared'
        ReusedFrom=$Origin.Batch;OriginalActions=$Origin.Total;OriginalLinkedModule=$Origin.LinkedModule;LinkedModule=$false
        OriginalLog=$Origin.Log;Log=$Origin.Log
        RequestId=$Consumer;Kind='Editor';Protocol=3;Revision='3.5';ModuleOnly=$false
        NativeExitCode=$null;SourcesChanged=$false;InputsBefore=$Origin.InputsAfter;InputsAfter=$Origin.InputsAfter
        GraphBefore=$Origin.GraphBefore;GraphAfter=$Origin.GraphAfter;NativeDigest=$Origin.NativeDigest;Products=$Origin.Products
        ReuseKey=$Origin.ReuseKey;Completed=0;Total=0;BuildSeconds=0;ReusedGraphAllowed=$true}
}

function Publish-FpsV32Build($Result) {
    # Called under both locks after committing the original receipt. No hashing,
    # process inspection or callbacks while the ticket index is held.
    if ($Result.Kind -ne 'Editor' -or $Result.State -ne 'Succeeded' -or $Result.Reused -or
        $Result.NativeExitCode -ne 0 -or $Result.ExitCode -ne 0 -or !$Result.ReuseKey -or !$Result.Products.Digest -or !$Result.NativeDigest -or $Result.SourcesChanged) {return}
    if (!$Result.Audience -or !$Result.ReportedSuccess) {return}
    $barrier=$false
    foreach ($client in @(Get-FpsV2Pending)) {
        if ([long]$client.Id.Substring(0,19) -gt ([datetime]$Result.EndedUtc).ToUniversalTime().Ticks) {break}
        if ($client.Revision -ne '3.5') {$barrier=$true; continue}
        if ($client.Kind -eq 'Review' -and !$client.AssetMutex) {continue}
        if ($client.Kind -ne 'Editor' -or $client.ReuseKey -cne $Result.ReuseKey -or $Result.Audience -notcontains $client.Id) {$barrier=$true;continue}
        if (([datetime]$client.DeadlineUtc).ToUniversalTime() -le [datetime]::UtcNow) {continue}
        if ($barrier) {
            # Recheck everything in the original caller after preceding writes have run.
            $path="$fpsV2Queue/Offers35/$($client.Id).json"
            if (![IO.File]::Exists($path)) {Write-FpsV2Record $path @{Producer=$Result.Batch}}
            continue
        }
        $receipt=New-FpsV32SharedResult $Result $client.Id 'OnCompletion'
        $receipt['Batch']=$Result.Batch
        $receipt['PreReadSeconds']=0
        $receipt['PreparationSeconds']=0
        $receipt['ProofSeconds']=0
        $receipt['Admission']='SharedResult'
        $receipt['Requests']=@($client.Id)
        $receipt['Label']=$client.Label
        $receipt['Workers']=0
        $receipt['RunSeconds']=0
        $receipt['RetryOf']=$client.RetryOf
        $receipt['StartedUtc']=$Result.EndedUtc
        $receipt['EndedUtc']=$Result.EndedUtc
        $receipt['WaitSeconds']=[Math]::Round((Get-FpsV3Age $client),2)
        if (![IO.File]::Exists("$fpsV2Queue/Leases/$($client.Id).live")) {continue}
        Write-FpsV2Record "$fpsV2Queue/Results/$($client.Id).json" $receipt
        [IO.File]::Move("$fpsV2Queue/Pending/$($client.Id).json","$fpsV2Queue/History/$($client.Id).json")
    }
}
