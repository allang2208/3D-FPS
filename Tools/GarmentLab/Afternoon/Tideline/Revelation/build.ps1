# Use the resident's own isolated FPSGAMEEditor host and keep the previous DLL.
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../../../..").Path
$live="$p/Plugins/AfternoonTraveler"
$output="F:/FPSGAMEData/ArtProduction/Afternoon/Tideline/R3"
$saved="$output/Restore"
& "$PSScriptRoot/compile.ps1" -Batch $output
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException] {$held=$true}
    if (Get-CimInstance Win32_Process -Filter "Name = 'UnrealEditor.exe'" | Where-Object {$_.CommandLine -like '*FPSGAME.uproject*'}) {throw 'Preserving the active editor and its loaded DLL'}
    if(!(Test-Path -LiteralPath $saved)){
        New-Item -ItemType Directory -Force -Path $saved | Out-Null
        foreach($f in 'UnrealEditor-AfternoonTraveler.dll','UnrealEditor-AfternoonTraveler.pdb','UnrealEditor.modules'){
            Copy-Item -LiteralPath "$live/Binaries/Win64/$f" -Destination $saved
        }
    }
    foreach($target in "$live/Resources","$output/Host/Plugins/AfternoonTraveler/Resources"){
        New-Item -ItemType Directory -Force -Path $target|Out-Null
        Copy-Item -LiteralPath "$p/SourceAssets/Afternoon/Tideline/R3/Fx/TideR3.bin" -Destination $target -Force
    }
    foreach($f in 'UnrealEditor-AfternoonTraveler.dll','UnrealEditor-AfternoonTraveler.pdb','UnrealEditor.modules'){
        Copy-Item -LiteralPath "$output/Host/Plugins/AfternoonTraveler/Binaries/Win64/$f" -Destination "$live/Binaries/Win64" -Force
    }
    Write-Output 'AfternoonTraveler R3 installed'
} finally {
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
