# UBT still owns dependency discovery and object reuse. These stamps decide when to gather
# again, and prevent a build from acknowledging a moving source tree.
function Get-FpsBuildDigest([string[]]$Lines) {
    [Array]::Sort($Lines,[StringComparer]::Ordinal)
    $sha=[Security.Cryptography.SHA256]::Create()
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes(($Lines -join [char]10))
        return [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','')
    } finally { $sha.Dispose() }
}
function Get-FpsBuildInputs([string]$Root,[switch]$HashNative) {
    $native=[Collections.Generic.List[string]]::new()
    $nativeOk=[bool]$HashNative
    $plainCandidates=@{}
    $reflection=[Collections.Generic.List[string]]::new()
    $all=[Collections.Generic.List[string]]::new()
    $layout=[Collections.Generic.List[string]]::new()
    $folders=[Collections.Generic.List[string]]::new()
    $folders.Add('Source')
    foreach ($dir in [IO.Directory]::GetDirectories("$Root/Plugins")) {
        if ([IO.Directory]::Exists("$dir/Source")) { $folders.Add("Plugins/$([IO.Path]::GetFileName($dir))/Source") }
        foreach ($file in [IO.DirectoryInfo]::new($dir).EnumerateFiles('*.uplugin')) {
            if ($nativeOk) {$native.Add($file.FullName)}
            $layout.Add("$($file.FullName)|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)")
        }
    }
    foreach ($rel in $folders) {
        foreach ($file in [IO.DirectoryInfo]::new("$Root/$rel").EnumerateFiles('*',[IO.SearchOption]::AllDirectories)) {
            if ($file.Extension -notin '.cpp','.c','.h','.hpp','.inl','.cppm','.cc','.cs','.ixx','.rc','.ispc','.ipp','.inc') {continue}
            $name=$file.FullName.Substring($Root.Length)
            $stamp="$name|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)"
            $all.Add($stamp)
            if ($nativeOk) {$native.Add($file.FullName)}
            # Let UBT handle edits to ordinary dependency-tracked headers. Keep
            # structural changes, generated/reflected headers, build rules, and
            # world identity inputs on the conservative gather path.
            if ($file.Extension -in '.cpp','.c','.cc') { $layout.Add($name) }
            elseif ($file.Extension -in '.h','.hpp','.inl','.ipp' -and $file.Length -le 512KB -and
                $name -notmatch '[\\/]WorldGeneration[\\/]|\.generated\.|\.gen\.|\.build\.' ) {
                $layout.Add($name)
                $plainCandidates[$file.FullName]=$stamp
            } else { $layout.Add($stamp) }
            # A few world-generation .cpp files contribute to the multiplayer content signature.
            if ($name -match '^[\\/]Source[\\/]FPSGAME[\\/]WorldGeneration[\\/](?:(?:Temperate|Forest)(?!.*(?:Capture|Compatibility))[^\\/]*|HillsTavern[^\\/]*|HillsWindmill|ChapelNavigationGeometry|HillsNightAssets)\.cpp$') {
                $layout.Add($stamp)
            }
        }
    }
    # Include added and removed assets in the roots enumerated by ConfigureHillsContentIdentity.
    # UBT ExternalDependencies alone cannot name a file that did not exist at the last gather.
    foreach ($rel in 'WorldGeneration/TemperateHills','WorldGeneration/VillageTavern','ForestPathStudy/VillageRegion',
        'Megaplant_Library/Tree_English_Oak','Megaplant_Library/Tree_Silver_Birch',
        'Megaplant_Library/Tree_Goat_Willow','Megaplant_Library/Shrub_Beach_Rose','EuropeanHornbeam/Geometry/SimpleWind') {
        $folder=[IO.DirectoryInfo]::new("$Root/Content/$rel")
        if (!$folder.Exists) {continue}
        foreach ($file in $folder.EnumerateFiles('*',[IO.SearchOption]::AllDirectories)) {
            if ($file.Extension -in '.uasset','.umap','.terrain','.layout','.dressing') {
                $layout.Add("$($file.FullName)|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)")
            }
        }
    }
    foreach ($rel in 'FPSGAME.uproject','Config/DefaultEngine.ini','Config/DefaultGame.ini',
        'Content/GameMaps/L_ForestPathVillage.umap','Saved/UnrealBuildTool/BuildConfiguration.xml') {
        $file=[IO.FileInfo]::new("$Root/$rel")
        if ($nativeOk -and $file.Exists -and $file.Extension -ne '.umap') {$native.Add($file.FullName)}
        if ($file.Exists) { $layout.Add("$rel|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)") }
    }
    # Inputs must be comparable even when only the metadata pass is requested.
    $structural=Get-FpsBuildDigest $layout.ToArray()
    $all.Add($structural)
    $strong=''
    if ($nativeOk) {
        $sha=[Security.Cryptography.SHA256]::Create()
        $proof=[Collections.Generic.List[string]]::new()
        try {
            # Reuse the provider. Sharing read/write/delete ensures nobody has to
            # wait for a source lock while saving or atomically replacing a file.
            foreach ($path in $native) {
                $handle=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,
                    ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
                try {
                    if ($plainCandidates.ContainsKey($path)) {
                        if ($handle.Length -gt 512KB) {throw 'Header changed during scan.'}
                        $bytes=[byte[]]::new([int]$handle.Length)
                        $offset=0
                        while ($offset -lt $bytes.Length) {
                            $read=$handle.Read($bytes,$offset,$bytes.Length-$offset)
                            if (!$read) {throw 'Short header read.'}
                            $offset+=$read
                        }
                        if ($handle.Length -ne $bytes.Length) {throw 'Header changed during scan.'}
                        $digest=$sha.ComputeHash($bytes)
                        if ([Text.Encoding]::ASCII.GetString($bytes) -match '\x00|\.generated\.h|\b(?:UCLASS|USTRUCT|UENUM|UINTERFACE|UDELEGATE|UFUNCTION|UPROPERTY|GENERATED_\w+|DECLARE_DYNAMIC_\w+|UHT_\w+)\b') {
                            $reflection.Add($plainCandidates[$path])
                        }
                    } else {$digest=$sha.ComputeHash($handle)}
                    $proof.Add("$path|"+[Convert]::ToBase64String($digest))
                }
                finally {$handle.Dispose()}
            }
            $strong=Get-FpsBuildDigest $proof.ToArray()
        } catch {
            # A lock or a disappearing file disables reuse, not the native build.
            Write-Verbose "No reusable native signature: $_"
        } finally {$sha.Dispose()}
    }
    if (!$strong) {
        # Module-only work, old callers and unreadable headers remain conservative.
        $reflection.Clear()
        foreach ($entry in $plainCandidates.Values) {$reflection.Add($entry)}
    }
    $reflection.Add("V33|$structural")
    $graph=Get-FpsBuildDigest $reflection.ToArray()
    return [pscustomobject]@{Graph=$graph; Inputs=(Get-FpsBuildDigest $all.ToArray()); Count=$all.Count-1;NativeDigest=$strong}
}

function Get-FpsBuildReport([string]$LogPath,[int]$NativeCode) {
    $category=if ($NativeCode -eq 0) {'Succeeded'} else {'BuildFailed'}
    $firstError='';$actions=0;$done=0;$sharing=$false;$lockTarget=''
    $cppDone35=0;$reportedSuccess=$false;$linkedModule=$false
    $compileError=$false;$otherLinkError=$false;$memory=$false;$explicitLock=$false
    # Localized linker quotes around the file name may be decoded as word characters.
    $outputPattern='(?i)(UnrealEditor-[a-z0-9_.-]+\.(?:dll|pdb))(?![a-z0-9_.])'
    if (Test-Path -LiteralPath $LogPath) {
        foreach ($line in (Read-FpsBuildLog -Path $LogPath)) {
            if ($line -match '^\[(\d+)/(\d+)\]') {
                $next=[int]$Matches[1];$actions=[int]$Matches[2]
                if ($next -gt $done -and $line -match '^\[\d+/\d+\]\s+Compile\b.*\.cpp\b') {$cppDone35++}
                $done=[Math]::Max($done,$next)
            }
            if ($NativeCode -eq 0) {
                if ($line -match '^\s*Result:\s*Succeeded\s*$') {$reportedSuccess=$true}
                if ($line -match '^\[\d+/\d+\].*\bLink\b.*\bUnrealEditor-FPSGAME\.dll\b') {$linkedModule=$true}
                continue
            }
            if (!$firstError -and $line -match 'error (?:C|LNK|MSB|UBT)\d+|:\s*error[: ]|fatal error|out of memory|Result: Failed') {
                $firstError=$line.Substring(0,[Math]::Min($line.Length,700))
            }
            if ($line -match 'fatal error C(?:1060|1076|3859)|out of (?:virtual )?memory|paging file is too small') {$memory=$true}
            elseif ($line -match 'error C\d{4}|:\s*error:') {$compileError=$true}
            elseif ($line -match 'error LNK(?:1104|1168)\b') {
                if ($line -match $outputPattern) {
                    $lockTarget=$Matches[1]
                    if ($line -match 'LNK1168\b') {$explicitLock=$true}
                } else {$otherLinkError=$true}
            } elseif ($line -match 'error LNK\d+') {$otherLinkError=$true}
            # UBA can report the Windows sharing violation before the native linker retries.
            if ($line -match 'being used by another process|sharing violation|ERROR_SHARING_VIOLATION|another process has locked|used by process' -and
                $line -match $outputPattern) {$sharing=$Matches[1]}
        }
    }
    if (!$lockTarget -and $sharing) {$lockTarget=$sharing}
    $retryable=$false
    if ($NativeCode -ne 0) {
        if ($memory) {$category='MemoryPressure'}
        elseif ($compileError -or $otherLinkError) {$category='CompileError'}
        elseif ($lockTarget) {
            $category='LinkBlocked'
            $retryable=($sharing -eq $lockTarget -or $explicitLock -or
                @(Get-FpsEditorOutputBlocker) -contains $lockTarget -or
                @(Get-FpsV2Blocker | Where-Object {$_.Kind -in 'Interactive','Commandlet'}).Count -gt 0)
            if ($retryable) {$firstError="Editor output in use: $lockTarget. $firstError"}
        }
    }
    return [ordered]@{State=$category;ExitCode=$NativeCode;NativeExitCode=$NativeCode;Log=$LogPath;Detail=$firstError
        ReportedSuccess=$reportedSuccess;LinkedModule=$linkedModule
        Completed=$done;CppCompleted=$cppDone35;Total=$actions;LockedOutput=$lockTarget;RetryableLink=$retryable}
}
