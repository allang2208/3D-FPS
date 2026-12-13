# mimicCaller (「模仿声音的求救者」) expressive voice & SFX candidate batch — Colab Ultra GPU.
# Uses Qwen3-TTS-12Hz-1.7B-VoiceDesign (`qwen3_voice`) & CustomVoice (`qwen3_custom`) for emotional
# terrified/weak Mandarin cries and uncanny dry protagonist echoes, plus MMAudio for SFX.
# Usage (after Colab worker notebook is running):
#   powershell -ExecutionPolicy Bypass -File Tools/WorldGeneration/QuarryCavern/MimicCaller/generate_mimic_caller_audio.ps1 -Only weak_cry_01,weak_cry_02,weak_cry_03,echo_male_01,echo_male_02,echo_female_01,echo_female_02
param(
    [string]$OutRoot = "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/Audio/V2_Emotion_20261213",
    [string[]]$Only = @(),
    [int]$NumVariants = 4
)
$ErrorActionPreference = "Stop"
$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "../../../..")
$Client = Join-Path $ProjectRoot "Tools/AudioPipeline/colab_audio_client.py"

$Jobs = @(
    # ── Expressive Outer-Zone Weak Cries (Qwen3-TTS VoiceDesign: terrified, exhausted, trembling, sobbing gasps) ──
    @{
        Key="weak_cry_01"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="救……救命……有人吗……"
        Instruct="一位身受重伤、被困在漆黑冰冷地下溶洞深处的年轻男性探险者，极度虚弱、惊恐发抖、气若游丝、带着哭腔和急促断续喘息，用颤抖破碎的微弱声音向远处求救，尾音发虚下沉。"
        Prefix="S_MimicCaller_WeakCry_01"; Seed=41101
    },
    @{
        Key="weak_cry_02"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="咳……救救我……腿……动不了了……"
        Instruct="身受重伤、惊恐绝望的年轻男性探险者，嗓音沙哑虚弱、痛苦发颤、带着明显的抽气与哽咽哭腔，在黑暗矿洞里上气不接下气地微弱呼救。"
        Prefix="S_MimicCaller_WeakCry_02"; Seed=41121
    },
    @{
        Key="weak_cry_03"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="别走……求求你……这里好黑……"
        Instruct="陷入极度恐惧与崩溃边缘的受伤男性探险者，用极其虚弱、颤抖发哑、带哭腔和短促吸气的声音哀求着喊人，声音几乎要断掉。"
        Prefix="S_MimicCaller_WeakCry_03"; Seed=41141
    },
    # ── Female Outer-Zone Weak Cries (Qwen3-TTS VoiceDesign: mirrors weak_cry_01 winning recipe) ──
    @{
        Key="weak_cry_female_01"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="救……救命……有人吗……"
        Instruct="一位身受重伤、被困在漆黑冰冷地下溶洞深处的年轻女性探险者，极度虚弱、惊恐发抖、气若游丝、带着哭腔和急促断续喘息，用颤抖破碎的微弱声音向远处求救，尾音发虚下沉。"
        Prefix="S_MimicCaller_WeakCry_Female_01"; Seed=41171
    },
    @{
        Key="weak_cry_female_02"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="别走……求求你……救救我……"
        Instruct="陷入极度恐惧与崩溃边缘的受伤年轻女性探险者，嗓音虚弱发哑、明显颤抖带哭腔和短促吸气，在黑暗溶洞深处绝望哀求呼救，声音几乎要断掉。"
        Prefix="S_MimicCaller_WeakCry_Female_02"; Seed=41181
    },
    @{
        Key="weak_cry_female_03"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.95"
        Prompt="好黑……有人在外面吗……帮帮我……"
        Instruct="受伤受冻、筋疲力尽的年轻女性探险者，气声很重、声音发抖哽咽、句间停顿急促喘息，用微弱颤抖的声音向洞口方向求救。"
        Prefix="S_MimicCaller_WeakCry_Female_03"; Seed=41191
    },
    # Consistent fixed-speaker alternative (Qwen3-TTS CustomVoice: Dylan with extreme terrified/weak acting)
    @{
        Key="weak_cry_dylan"; Engine="qwen3_custom"; Voice="Dylan"; Lang="Chinese"; Temp="0.95"
        Prompt="救……救命……有人在外面吗……别走……"
        Instruct="用极度虚弱、惊恐发抖、带着哭腔和急促喘息的气声绝望求救，嗓音嘶哑断续，仿佛受了重伤快撑不住了。"
        Prefix="S_MimicCaller_WeakCry_Dylan"; Seed=41161
    },
    # ── Mid-Zone Uncanny Protagonist Dry Voices (干声, zero reverb; monster mimicking player's voice) ──
    @{
        Key="echo_male_01"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.92"
        Prompt="救命……有人吗……快过来……"
        Instruct="低沉略带沙哑的青年男性近距离干声，前半句惊恐颤抖带气声呼救，后半句语调突然发平变得冰冷生硬、停顿诡异，像是怪物正在生硬模仿人类声音诱骗猎物，无混响。"
        Prefix="S_MimicCaller_PlayerEcho_Male_01"; Seed=41201
    },
    @{
        Key="echo_male_02"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.92"
        Prompt="好冷……帮帮我……别丢下我……"
        Instruct="低沉略带沙哑的青年男性近距离干声，声音发抖急促、带着诡异停顿和窒息感气声，恐惧中透出一丝非人的冰冷僵硬感，无混响。"
        Prefix="S_MimicCaller_PlayerEcho_Male_02"; Seed=41221
    },
    @{
        Key="echo_female_01"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.92"
        Prompt="救命……有人吗……快过来……"
        Instruct="清亮略带沙哑的青年女性近距离干声，前半句极度惊恐发颤带哭腔求救，后半句语调突然发平变得冰冷诡异，仿佛被黑暗中的怪物拙劣模仿人声，无混响。"
        Prefix="S_MimicCaller_PlayerEcho_Female_01"; Seed=41301
    },
    @{
        Key="echo_female_02"; Engine="qwen3_voice"; Lang="Chinese"; Temp="0.92"
        Prompt="好冷……帮帮我……别丢下我……"
        Instruct="清亮略带沙哑的青年女性近距离干声，声音颤抖断续带急促抽气与哭腔，尾音发虚发平透出诡异恐怖谷感，无混响。"
        Prefix="S_MimicCaller_PlayerEcho_Female_02"; Seed=41321
    },
    # ── Horror SFX (MMAudio large_44k_v2 — tightened horror-grade prompts) ──
    @{ Key="crystal_friction"; Engine="mmaudio"; Prompt="sharp quartz crystal shards scraping and grinding slowly across wet limestone rock, eerie high metallic glass ringing resonance, dark silent cave horror atmosphere, close foley"; Neg="music, melody, speech, voice, singing, drums, wind, thunder, static noise"; Duration="6.0"; Prefix="S_MimicCaller_CrystalFriction_Loop"; Seed=42401 },
    @{ Key="shriek"; Engine="mmaudio"; Prompt="terrifying piercing crystal alien monster screech and sudden predatory shriek, sharp shattering glass overtone, aggressive horror creature attack scream, clean recording"; Neg="music, melody, human speech, talking, guitar, drums, applause, siren"; Duration="2.4"; Prefix="S_MimicCaller_Shriek"; Seed=42501 },
    @{ Key="burn_scream"; Engine="mmaudio"; Prompt="agonized inhuman monster screeching in pain while engulfed in sudden roaring flames, intense fire whoosh crackling blaze and glass crystals cracking and popping in heat"; Neg="music, speech, talking, melody, laughter, applause, engine"; Duration="3.2"; Prefix="S_MimicCaller_BurnScream"; Seed=42601 },
    @{ Key="heartbeat"; Engine="mmaudio"; Prompt="isolated slow heavy human heartbeat, deep muffled sub-bass lub-dub thumping from inside a tense chest, clean silence between slow beats, horror stethoscope"; Neg="music, drums, percussion, beatbox, speech, voice, crowd, melody, synth, static"; Duration="6.0"; Prefix="S_MimicCaller_Heartbeat_Loop"; Seed=42701 },
    @{ Key="whisper"; Engine="mmaudio"; Prompt="overlapping eerie ghostly breathy whispers circling in pitch black darkness, cold sinister unintelligible hushed murmuring, psychological horror hallucination"; Neg="music, loud speech, singing, melody, laughter, wind storm, static"; Duration="4.0"; Prefix="S_MimicCaller_HallucinationWhisper"; Seed=42801 },
    @{ Key="rockfall"; Engine="mmaudio"; Prompt="several small limestone pebbles and sharp rock chips breaking loose from a cave ceiling, falling and clattering crisply onto hard stone floor with light pebble bounce, dry cave foley"; Neg="music, explosion, gunshot, thunder, speech, voice, landslide roar, wind"; Duration="2.4"; Prefix="S_MimicCaller_Rockfall"; Seed=42901 }
)

$OnlyFlat = @()
foreach ($Item in $Only) { $OnlyFlat += ($Item -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }

foreach ($J in $Jobs) {
    if ($OnlyFlat.Count -gt 0 -and -not ($OnlyFlat -contains $J.Key)) { continue }
    $Out = "$OutRoot/$($J.Key)"
    $CmdArgs = @("-u", $Client, "generate", "--transport", "http", "--engine", $J.Engine, "--prompt", $J.Prompt, "--num-variants", "$NumVariants", "--seed", "$($J.Seed)", "--prefix", $J.Prefix, "--out-dir", $Out)
    if ($J.ContainsKey("Duration")) { $CmdArgs += @("--duration", $J.Duration) }
    if ($J.ContainsKey("Neg")) { $CmdArgs += @("--negative-prompt", $J.Neg) }
    if ($J.ContainsKey("Lang")) { $CmdArgs += @("--lang-code", $J.Lang) }
    if ($J.ContainsKey("Voice")) { $CmdArgs += @("--voice", $J.Voice) }
    if ($J.ContainsKey("Instruct")) { $CmdArgs += @("--instruct", $J.Instruct) }
    if ($J.ContainsKey("Temp")) { $CmdArgs += @("--temperature", $J.Temp) }
    Write-Host "[MimicCallerAudio] $($J.Key) ($($J.Engine)) -> $Out"
    & python @CmdArgs
    if ($LASTEXITCODE -ne 0) { Write-Warning "[MimicCallerAudio] $($J.Key) failed (exit $LASTEXITCODE)" }
}
