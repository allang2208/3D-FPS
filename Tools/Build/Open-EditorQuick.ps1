param(
    [string]$Map,
    [switch]$CheckPlatformSDKs,
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8'
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$project = (Get-Item -LiteralPath (Join-Path $projectRoot 'FPSGAME.uproject')).FullName
$editor = (Get-Item -LiteralPath (Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe')).FullName
$instances = Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"
foreach ($instance in $instances) {
    if ([string]::IsNullOrWhiteSpace($instance.CommandLine) -or
        $instance.CommandLine.Replace('/', '\').IndexOf($project, [StringComparison]::OrdinalIgnoreCase) -ge 0 -or
        $instance.CommandLine -match '(?:^|[="\s])(?:\.\\)?FPSGAME\.uproject(?:$|["\s])') {
        Write-Output "An editor or commandlet already has this project open (PID $($instance.ProcessId))."
        return
    }
}

$launchArgs = @("`"$project`"")
if ($Map) {
    if (!$Map.StartsWith('/Game/', [StringComparison]::Ordinal) -or $Map -match '["\\:]|(?:^|/)\.{1,2}(?:/|$)') {
        throw 'Use a project map package such as /Game/GameMaps/L_ForestPathVillage.'
    }
    $contentRoot = Join-Path $projectRoot 'Content'
    $mapFile = Join-Path $contentRoot ($Map.Substring(6) + '.umap')
    if (!(Test-Path -LiteralPath $mapFile -PathType Leaf)) { throw "Map package missing: $Map" }
    $launchArgs += "`"$Map`""
} else {
    $launchArgs += '-FPSQuickEditor'
}
# UE's optional UBT platform-status probe shares the native build queue. Editing
# content on a manual-SDK workstation does not require a fresh platform report.
$launch = [Diagnostics.ProcessStartInfo]::new()
$launch.FileName = $editor
$launch.WorkingDirectory = $projectRoot
$launch.UseShellExecute = $false
$launch.Arguments = $launchArgs -join ' '
if ($CheckPlatformSDKs) {
    $launch.EnvironmentVariables['UE_SKIP_UBT_SDK_SETUP'] = '0'
} elseif ([string]::IsNullOrWhiteSpace($env:UE_SDKS_ROOT)) {
    $launch.EnvironmentVariables['UE_SKIP_UBT_SDK_SETUP'] = '1'
}
[void][Diagnostics.Process]::Start($launch)
