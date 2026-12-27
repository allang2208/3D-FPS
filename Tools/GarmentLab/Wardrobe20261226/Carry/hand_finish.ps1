param([switch]$Rescan)
$ErrorActionPreference='Stop'
if(!$Rescan){
    $gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
    $ready=$false
    try{
        do {
            $held=$false
            try{
                try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
                if(Get-Process UnrealEditor -ErrorAction SilentlyContinue){
                    $live=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'")
                    if($live.Where({$_.CommandLine -notmatch '-RenderOffscreen' -or $_.CommandLine -notmatch '-unattended'}).Count){throw 'Preserve editor state'}
                }else{
                    python "$PSScriptRoot/hand_publish.py" publish
                    if($LASTEXITCODE){throw 'publish'}
                    $ready=$true
                }
            }finally{if($held){$gate.ReleaseMutex()}}
            if(!$ready){Start-Sleep -Seconds 15}
        }while(!$ready)
    }finally{$gate.Dispose()}
}
& "$PSScriptRoot/batch.ps1" hand_live Hand27After
if($LASTEXITCODE){throw 'readback'}
& "$PSScriptRoot/batch.ps1" contact Hand27After
if($LASTEXITCODE){throw 'motion'}
python "$PSScriptRoot/hand_publish.py" register
if($LASTEXITCODE){throw 'registry'}
python "$PSScriptRoot/hand_roster.py"
if($LASTEXITCODE){throw 'active harness inventory'}
& "$PSScriptRoot/hand_films.ps1" After
