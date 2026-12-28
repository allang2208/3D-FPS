# One caller-owned plan, one work window. These functions never start work
# from a queue record, infer independence, or retry steps with side effects.
function Get-FpsPlanPath([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value -notmatch '^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\[^\\]+\\)') {
        throw "An absolute plan path is required: $Value"
    }
    return [IO.Path]::GetFullPath($Value)
}

function Get-FpsPlanHash([string]$Path) {
    $before=[IO.FileInfo]::new($Path)
    if (!$before.Exists) {throw "Missing required file: $Path"}
    $stamp=$before.LastWriteTimeUtc.Ticks
    $length=$before.Length
    $hash=(Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash
    $before.Refresh()
    if (!$hash -or !$before.Exists -or $before.Length -ne $length -or $before.LastWriteTimeUtc.Ticks -ne $stamp) {
        throw "File changed while reading: $Path"
    }
    return $hash
}

function Assert-FpsPlanPins([hashtable]$Pins) {
    foreach ($path in $Pins.Keys) {
        if ((Get-FpsPlanHash $path) -cne $Pins[$path]) {throw "Plan input changed: $path"}
    }
}

function Assert-FpsPlanDestinations([hashtable]$Expected) {
    foreach ($path in $Expected.Keys) {
        if (Test-Path -LiteralPath $path -ErrorAction Stop) {throw "Expected a new output. Preserve the existing file: $path"}
    }
}

function Read-FpsPlanParameters([string]$Path,[Collections.IDictionary]$Values,[bool]$Publisher) {
    # Resolve the full call shape before stage one. Parse the file as data;
    # do not run a stage or its dynamic parameters during admission.
    $tokens=$null;$parseErrors=$null
    $ast=[Management.Automation.Language.Parser]::ParseFile($Path,[ref]$tokens,[ref]$parseErrors)
    if ($parseErrors.Count) {throw "Cannot load plan script $Path. $($parseErrors[0].Message)"}
    $names=@{}
    foreach ($decl in $ast.ParamBlock.Parameters) {
        $name=$decl.Name.VariablePath.UserPath
        $names[$name]=$true
        foreach ($attr in $decl.Attributes) {
            if ($attr.TypeName.Name -notin 'Parameter','ParameterAttribute') {continue}
            foreach ($flag in $attr.NamedArguments) {
                if ($flag.ArgumentName -eq 'Mandatory' -and ($flag.ExpressionOmitted -or $flag.Argument.Extent.Text -eq '$true') -and
                    !$Values.Contains($name)) {throw "Missing named argument $name for $Path"}
            }
        }
    }
    if ($Publisher -and !$names.ContainsKey('BeforePublish')) {throw "Publisher needs a BeforePublish callback: $Path"}
    if ($Values.Contains('BeforePublish')) {throw 'The plan owns the publication guard.'}
    $copy=@{}
    foreach ($name in $Values.Keys) {
        if (!$names.ContainsKey($name)) {throw "Unknown argument $name for $Path"}
        $value=$Values[$name]
        if ($value -is [scriptblock]) {throw 'Pass values, not callbacks, to plan steps.'}
        if ($value -is [array]) {$value=$value.Clone()}
        $copy[$name]=$value
    }
    return $copy
}

function New-FpsTaskPlan([hashtable[]]$Specs,[string[]]$Files,[hashtable]$Limits) {
    if (!$Specs.Count) {throw 'Empty work plan.'}
    $items=[Collections.Generic.List[object]]::new()
    $pins=@{};$fresh=@{};$firstSeen=@{}
    $ram=4096;$commit=0;$workers=64;$timeout=1440
    $port=[bool]$Limits.AssetMutex
    $kind='Review'
    $allowed='ScriptPath','Parameters','Label','Kind','AssetMutex','RequiredMB','RequiredCommitMB','WaitMinutes','MaxActions','Protect','Creates','ExitFile','Publishes','NewDirectory'
    foreach ($value in $Files) {
        $path=Get-FpsPlanPath $value
        $pins[$path]=Get-FpsPlanHash $path
    }
    foreach ($spec in $Specs) {
        $number=$items.Count+1
        if (!$spec -or !$spec.ScriptPath) {throw "Step $number requires a script."}
        foreach ($field in $spec.Keys) {
            if ($field -notin $allowed) {throw "Unsupported plan field $field in step $number"}
        }
        if ($spec.Kind -notin 'Review','Commandlet') {throw "Step $number must specify Review or Commandlet. Keep builds and packages whole."}
        if ($spec.Kind -eq 'Commandlet') {$kind='Commandlet'}
        if ($spec.Publishes -and ($number -ne $Specs.Count -or $number -eq 1 -or !$spec.NewDirectory -or $spec.Kind -ne 'Commandlet')) {
            throw 'A publication must be the final commandlet.'
        }
        if ($spec.Publishes -or $spec.AssetMutex) {$port=$true}
        $path=Get-FpsPlanPath $spec.ScriptPath
        if ([IO.Path]::GetExtension($path) -ne '.ps1') {throw "Expected a PowerShell script: $path"}
        if (!$pins.ContainsKey($path)) {$pins[$path]=Get-FpsPlanHash $path}
        $values=if ($spec.ContainsKey('Parameters')) {$spec.Parameters} else {@{}}
        if ($values -isnot [Collections.IDictionary]) {throw "Step $number requires named arguments."}
        $named=Read-FpsPlanParameters $path $values ([bool]$spec.Publishes)
        $title=if ($spec.Label) {[string]$spec.Label} else {[IO.Path]::GetFileName($path)}
        $created=@();$keep=@();$newDir=''
        if ($spec.NewDirectory) {
            $newDir=Get-FpsPlanPath $spec.NewDirectory
            if ($fresh.ContainsKey($newDir)) {throw "Two steps share an output directory: $newDir"}
            $fresh[$newDir]=$number
        }
        foreach ($v in $spec.Creates) {
            $file=Get-FpsPlanPath $v
            if ($fresh.ContainsKey($file) -or $firstSeen.ContainsKey($file)) {throw "Conflicting output: $file"}
            $fresh[$file]=$number
            $created+=$file
        }
        foreach ($v in $spec.Protect) {
            $file=Get-FpsPlanPath $v
            if (!$fresh.ContainsKey($file) -and !$firstSeen.ContainsKey($file) -and [IO.File]::Exists($file)) {
                if (!$pins.ContainsKey($file)) {$pins[$file]=Get-FpsPlanHash $file}
            }
            $firstSeen[$file]=$number
            $keep+=$file
        }
        $exitPath=''
        if ($spec.ExitFile) {
            $exitPath=Get-FpsPlanPath $spec.ExitFile
            if ($created -notcontains $exitPath) {throw 'ExitFile must be a fresh output of this step.'}
        }
        if ($number -lt $Specs.Count -and !$created.Count) {
            throw "Step $number must identify a new handoff file. Keep inseparable actions inside one script."
        }
        $req=if ($spec.ContainsKey('RequiredMB')) {[int]$spec.RequiredMB} else {8192}
        $res=[int]$spec.RequiredCommitMB
        $cap=if ($spec.ContainsKey('MaxActions')) {[int]$spec.MaxActions} else {16}
        $wait=if ($spec.ContainsKey('WaitMinutes')) {[int]$spec.WaitMinutes} else {120}
        if ($req -lt 4096 -or $req -gt 131072 -or $res -lt 0 -or $res -gt 1048576 -or
            $cap -lt 1 -or $cap -gt 64 -or $wait -lt 1 -or $wait -gt 1440) {throw "Invalid budget for $title"}
        $ram=[Math]::Max($ram,$req);$commit=[Math]::Max($commit,$res)
        $workers=[Math]::Min($workers,$cap);$timeout=[Math]::Min($timeout,$wait)
        $items.Add([pscustomobject]@{Index=$number;Script=$path;Arguments=$named;Label=$title;Kind=$spec.Kind
            Creates=$created;Protect=$keep;NewDirectory=$newDir;ExitFile=$exitPath;Publishes=[bool]$spec.Publishes})
    }
    foreach ($path in $fresh.Keys) {
        if ($pins.ContainsKey($path)) {throw "An input cannot be replaced by a plan output: $path"}
    }
    Assert-FpsPlanDestinations $fresh
    $ram=[Math]::Max($ram,[int]$Limits.RequiredMB)
    $commit=[Math]::Max($commit,[int]$Limits.RequiredCommitMB)
    if ($Limits.MaxActions) {$workers=[Math]::Min($workers,[int]$Limits.MaxActions)}
    if ($Limits.WaitMinutes) {$timeout=[Math]::Min($timeout,[int]$Limits.WaitMinutes)}
    return [pscustomobject]@{Items=$items.ToArray();Pins=$pins;Fresh=$fresh;Kind=$kind;AssetMutex=$port
        RequiredMB=$ram;RequiredCommitMB=$commit;MaxActions=$workers;WaitMinutes=$timeout}
}
