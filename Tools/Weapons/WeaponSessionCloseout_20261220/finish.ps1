$ErrorActionPreference='Stop'
$project=(Get-Location).Path
$out=Join-Path $project 'Saved/BuildEditor'
New-Item -ItemType Directory -Force -Path $out|Out-Null
$log=Join-Path $out ("WeaponSessionCloseout-"+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
$build='E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
 do {
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(50))}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Interrupted UE operation.'}
    if(!$held){throw 'UE gate busy'}
    $busy=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='dotnet.exe' OR Name='cl.exe' OR Name='UnrealBuildTool.exe' OR Name='link.exe'"|Where-Object{
        $_.Name -in @('cl.exe','link.exe','UnrealBuildTool.exe') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or ($_.Name -match 'UnrealEditor' -and $_.CommandLine.Replace('/','\').Contains("$project\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase))
    })
    if($busy.Count){
        $gate.ReleaseMutex();$held=$false
        if($busy.Name -contains 'UnrealEditor.exe'){throw 'Active main editor, preserving open window.'}
        Start-Sleep -Seconds 6
    }
 }while(!$held)
 if(!(Test-Path -LiteralPath "F:/FPSGAMEData/ArtProduction/WeaponSessionCloseout_20261220/published.json")){
    & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -B "$PSScriptRoot/publish.py"
    if($LASTEXITCODE){throw 'LOD publish failed'}
 }
 $where="Work/WeaponSessionCloseout_20261220/lastbuild.txt"
 Set-Content -LiteralPath $where -Value $log -Encoding utf8
 Write-Output $log
 & $build FPSGAMEEditor Win64 Development "-Project=$project\FPSGAME.uproject" -NoHotReloadFromIDE -FromMsBuild -MaxParallelActions=5 *> $log
 $rc=$LASTEXITCODE
 Get-Content -LiteralPath $log -Tail 12
 if($rc){Select-String -LiteralPath $log -Pattern 'error C[0-9]+|error LNK|fatal error|error MSB'|Select-Object -First 10|ForEach-Object {$_.Line}}
 exit $rc
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
