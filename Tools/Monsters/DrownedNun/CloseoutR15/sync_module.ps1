param([string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$batch="$Data/ArtProduction/DrownedNun/20261222-CloseoutR15"
$dest="$batch/Peers/FPSGAME"
$gate=[Threading.Mutex]::new($false,'Local\FPSGAME-LordsR15-PrivatePeers')
$held=$false
try {
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    $receipt=Get-Content -LiteralPath "$batch/peer.json" -Raw|ConvertFrom-Json
    if($receipt.host -ne $dest){throw 'Unexpected host'}
    $dll='Binaries/Win64/UnrealEditor-FPSGAME.dll'
    if((Get-FileHash -LiteralPath "$dest/$dll").Hash -ne $receipt.module){throw 'Unexpected peer change'}
    $live=Get-Item "$project/$dll"
    foreach($file in 'Development/DrownedNunWire.cpp','Monsters/DrownedNunAttacks.cpp','Monsters/DrownedNunShield.cpp'){
        $src=Get-Item "$project/Source/FPSGAME/$file"
        $obj=Get-Item "$project/Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/$($src.Name).obj"
        if($obj.LastWriteTimeUtc -lt $src.LastWriteTimeUtc -or $live.LastWriteTimeUtc -lt $obj.LastWriteTimeUtc){throw "Waiting for $file"}
    }
    $hash=(Get-FileHash -LiteralPath $live.FullName).Hash
    if($hash -eq $receipt.module){Write-Output "Current $hash";return}
    $tag=Get-Date -Format 'HHmmss'
    Copy-Item -LiteralPath "$batch/peer.json" -Destination "$batch/peer-$tag.json"
    [IO.File]::Copy($live.FullName,"$dest/$dll",$true)
    if((Get-FileHash -LiteralPath "$dest/$dll").Hash -ne $hash){throw 'Rebuild during sync'}
    $receipt.module=$hash
    $receipt.stamp=Get-Date -Format s
    $receipt|ConvertTo-Json|Set-Content -LiteralPath "$batch/peer.json" -Encoding utf8
    Write-Output "Updated $hash"
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
