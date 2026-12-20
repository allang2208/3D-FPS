param([switch]$Restore)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../..").Path
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    do{
        try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(20))}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Previous authoring operation interrupted'}
        if(!$held){throw 'UE batch still in progress'}
        $active=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" |Where-Object{
            !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$project\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
        })
        if($active.Count){
            if($active.Name -contains 'UnrealEditor.exe'){throw 'Interactive main editor active, preserve its loaded copies'}
            $gate.ReleaseMutex();$held=$false
            Start-Sleep -Seconds 12
        }
    }while(!$held)
    $opts=@('-3.11','-B',"$PSScriptRoot/publish.py")
    if($Restore){$opts+='--restore'}
    & py @opts
    if($LASTEXITCODE){throw 'Weapon LOD publication did not complete'}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
