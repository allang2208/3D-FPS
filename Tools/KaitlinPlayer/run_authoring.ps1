param([string]$Stage='assemble',[switch]$AllowMainProjectEditor,[string]$HostProject)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($Stage -notmatch '^[a-zA-Z0-9_]+$') {throw 'Invalid Kaitlin stage name.'}
$entry=Get-Item -LiteralPath (Join-Path $PSScriptRoot ($Stage+'.py'))
if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Expected a physical Python source.' }
# The main project must never be used as the isolated authoring host.
if (!$HostProject) { $HostProject=Join-Path $project 'SourceAssets/KaitlinPlayer20261023/AuthorHost/KaitlinAuthor.uproject' }
if (!(Test-Path -LiteralPath $HostProject -PathType Leaf)) {
    throw 'Restore a new standalone host using PLR-KAIT-R01/restore_host.py and pass -HostProject. See Closeout.md.'
}
$hostFile=Get-Item -LiteralPath $HostProject
if ($hostFile.Name -cne 'KaitlinAuthor.uproject' -or ($hostFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'Invalid host project.'}
$hostContent=Get-Item -LiteralPath (Join-Path $hostFile.Directory.FullName 'Content')
if (!$hostContent.PSIsContainer) {throw 'The host must have its own Content directory.'}
for ($node=$hostContent; $null -ne $node; $node=$node.Parent) {
    if ($node.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'A host directory is redirected.'}
    if ($node.FullName -eq (Join-Path $project 'Content')) {throw 'Refusing managed Content.'}
}
if ($AllowMainProjectEditor) {Write-Verbose 'The shared queue decides editor exclusion.'}
& (Join-Path $queue 'Invoke-UEPython.ps1') -ProjectFile $hostFile.FullName -ScriptPath $entry.FullName -Options @('-AllowCommandletRendering','-RenderOffscreen','-ExecCmds=TextureGraph.AllowCommandlets 1,Editor.AsyncSkinnedAssetCompilation 0','-d3d12','-sm6')
