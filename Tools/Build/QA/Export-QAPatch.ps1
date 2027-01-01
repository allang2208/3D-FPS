# Produce a single transferable ZIP with exactly one Update.cmd-compatible directory.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$From,
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$To,
    [string]$Root='F:\FPSGAMEData\Builds\QA'
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
Add-Type -AssemblyName System.IO.Compression
$label=(Get-QALabel $From)+'_to_'+(Get-QALabel $To)
$src=Get-QAPath $Root "Patches/$label"
$dest=Get-QAPath $Root "Patches/$label.zip"
if ($From -ge $To -or (Test-Path -LiteralPath $dest)) { throw 'Check patch range and existing ZIP.' }
$key=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
try {
    $intent=Get-QAPath $src 'patch.json'
    $doc=Read-QASigned $intent $key 'Patch'
    $version=Read-QAVersion (Get-QAPath $src 'version.json') $key
    if ($doc.Label -cne $label -or $doc.From -ne $From -or $doc.To -ne $To -or $version.Number -ne $To) { throw 'Unexpected patch identity.' }
    $expected=@{'patch.json'=(Get-QAHash $intent);'version.json'=$doc.Target}
    foreach ($b in $doc.Blobs) {
        $name=([int]$b.Index).ToString()+'.bin'
        $expected.Add($name,$b.Hash)
    }
    Assert-QARoom $dest ($doc.DownloadBytes + 64MB)
    $tmp=Get-QAPath $Root ('.work/'+$label+'-'+[guid]::NewGuid().ToString('N')+'.zip')
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($tmp))
    $stream=[IO.File]::Open($tmp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        $zip=[IO.Compression.ZipArchive]::new($stream,[IO.Compression.ZipArchiveMode]::Create,$true)
        try {
            foreach ($name in ($expected.Keys|Sort-Object)) {
                $file=[IO.File]::OpenRead((Get-QAPath $src $name))
                try {
                    $member=$zip.CreateEntry("$label/$name",[IO.Compression.CompressionLevel]::NoCompression)
                    $data=$member.Open()
                    try { $file.CopyTo($data) } finally { $data.Dispose() }
                } finally { $file.Dispose() }
            }
        } finally { $zip.Dispose() }
    } finally { $stream.Dispose() }
    $stream=[IO.File]::OpenRead($tmp)
    try {
        $zip=[IO.Compression.ZipArchive]::new($stream,[IO.Compression.ZipArchiveMode]::Read,$true)
        try {
            if ($zip.Entries.Count -ne $expected.Count) { throw 'Missing ZIP entries.' }
            foreach ($name in $expected.Keys) {
                $data=$zip.GetEntry("$label/$name").Open()
                try {
                    if ((Get-FileHash -Algorithm SHA256 -InputStream $data).Hash -ne $expected[$name]) { throw "ZIP member mismatch: $name" }
                } finally { $data.Dispose() }
            }
        } finally { $zip.Dispose() }
    } finally { $stream.Dispose() }
    [IO.File]::Move($tmp,$dest)
    Write-Output "$dest : $($expected.Count) members, $([IO.FileInfo]::new($dest).Length) bytes. SHA256 $(Get-QAHash $dest)"
} finally { $key.Dispose() }
