# Copy an immutable asset index into the isolated user directory to avoid
# scanning the entire library independently on each headless peer.
param([string]$Destination)
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path
$target=[IO.Path]::GetFullPath($Destination)
$workspace=[IO.Path]::GetFullPath("$root/Work/GenericAmmoAuthority_20261218/")
if(!$target.StartsWith($workspace,[StringComparison]::OrdinalIgnoreCase)){throw 'invalid audit directory'}
$source="$root/Intermediate/CachedAssetRegistry"
$index="$source/CachedAssetRegistry_0.ref"
if(!(Test-Path -LiteralPath $index)){return}
$file=(Get-Content -LiteralPath $index -Raw).Trim()
if($file -notmatch '^CachedAssetRegistry_0_[0-9a-f]+\.bin$'){return}
$folder="$target/Intermediate/CachedAssetRegistry"
New-Item -ItemType Directory -Path $folder -Force|Out-Null
Copy-Item -LiteralPath "$source/$file" -Destination "$folder/$file"
[IO.File]::WriteAllText("$folder/CachedAssetRegistry_0.ref",$file)
Copy-Item -LiteralPath "$root/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$target/Intermediate/CachedAssetRegistryDiscovery.bin"
