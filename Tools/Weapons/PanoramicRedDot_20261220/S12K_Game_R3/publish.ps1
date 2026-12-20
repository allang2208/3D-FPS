param([switch]$Restore)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    $deadline=[DateTime]::UtcNow.AddMinutes(12)
    do{
        if([DateTime]::UtcNow -gt $deadline){throw 'Active main commandlet, deferred'}
        try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(12))}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Previous authoring operation interrupted'}
        if(!$held){throw 'UE batch still in progress'}
        $active=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" |Where-Object{
            !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$project\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
        })
        if($active.Count){
            if($active.Name -contains 'UnrealEditor.exe'){throw 'Interactive main editor active, preserve its loaded copies'}
            $gate.ReleaseMutex();$held=$false
            Start-Sleep -Seconds 6
        }
    }while(!$held)
    $opts=@('-B',"$PSScriptRoot/publish.py")
    if($Restore){$opts+='--restore'}
    & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" @opts
    if($LASTEXITCODE){throw 'S12K RD-01 transfer did not complete'}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
