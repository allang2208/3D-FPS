# FPSGAME Colab GPU Audio Generation Batch: Sword Parry + Wooden Shield Parry
# References existing sword normal block SFX:
#   S_MeleeBlock_01.wav (0.68s, 48kHz, centroid 5565 Hz, 98% >3kHz bright cold-steel clash)
#   S_MeleeBlock_02.wav (0.64s, 48kHz, centroid 6044 Hz, 99% >3kHz bright cold-steel clash)
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\generate_parry_candidates.ps1 [-Url https://xxx.trycloudflare.com] [-Token xxx]

param(
    [string]$Url = "",
    [string]$Token = "",
    [string]$Engine = "mmaudio"
)

$ErrorActionPreference = "Stop"
$Client = "D:\FPS3D\FPSGAME\Tools\AudioPipeline\colab_audio_client.py"
$OutRoot = "D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\AudioR1"
$ConnArgs = @()
if ($Url) { $ConnArgs += @("--url", $Url) }
if ($Token) { $ConnArgs += @("--token", $Token) }

Write-Host "=== 1. Checking Colab Audio Worker Health ==="
python $Client @ConnArgs health

Write-Host "=== 2. Generating Sword Parry SFX Candidates (4 variants, cold-steel family) ==="
python $Client @ConnArgs generate `
    --engine $Engine `
    --prompt "Single crisp high-pitched cold steel sword parry deflection, sharp hardened blade edge violently clashing and deflecting another steel sword, instant bright crystalline metallic ring and high resonant shimmer, decisive melee combat parry impact, dry close-mic studio game foley, single hit, no music, no voices" `
    --negative-prompt "music, singing, speech, crowd, applause, multiple hits, repeated clashing, long cathedral reverb, gunfire, explosion, thunder, soft dull thud, low rumble, ambient noise" `
    --duration 1.6 `
    --num-variants 4 `
    --seed 1128 `
    --steps 30 `
    --guidance-scale 4.5 `
    --prefix "sword_parry" `
    --out-dir "$OutRoot\SwordParry"

Write-Host "=== 3. Generating Wooden Shield Parry SFX Candidates (4 variants, oak + iron boss buckler) ==="
python $Client @ConnArgs generate `
    --engine $Engine `
    --prompt "Single crisp medieval wooden buckler shield parry deflection, steel sword blade slamming and deflecting off thick solid oak wood shield with forged iron center boss and metal rim, punchy solid hardwood impact thwack fused simultaneously with bright sharp iron boss metallic parry ring, decisive combat parry, dry close-mic studio game foley, single hit, no music, no voices" `
    --negative-prompt "music, singing, speech, crowd, applause, multiple hits, repeated hits, long reverb hall, gunfire, explosion, wood shattering, breaking planks, hollow cardboard, mud, ambient noise" `
    --duration 1.6 `
    --num-variants 4 `
    --seed 2228 `
    --steps 30 `
    --guidance-scale 4.5 `
    --prefix "wooden_shield_parry" `
    --out-dir "$OutRoot\WoodenShieldParry"

Write-Host "=== Done! Review Candidates/ and provenance.json in $OutRoot ==="
