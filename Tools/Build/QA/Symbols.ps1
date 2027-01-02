# Developer-only PDB symbol archive helpers for QA builds.
# Keeps large (~870 MiB) FPSGAME.pdb files outside Windows/ so friend packages stay small
# and BootstrapHash / updater compatibility remain untouched.

function Get-QAPeCodeViewInfo([string]$ExePath) {
    $info = [ordered]@{
        PeTimestamp = 0
        PdbGuid     = ''
        PdbAge      = 0
        PdbName     = ''
    }
    if (![IO.File]::Exists($ExePath)) { return $info }
    $fs = [IO.File]::OpenRead($ExePath)
    $br = [IO.BinaryReader]::new($fs)
    try {
        if ($fs.Length -lt 0x100) { return $info }
        $fs.Position = 0x3C
        $peOff = $br.ReadInt32()
        $fs.Position = $peOff
        if ($br.ReadUInt32() -ne 0x00004550) { return $info } # "PE\0\0"
        $null = $br.ReadUInt16() # Machine
        $numSections = $br.ReadUInt16()
        $info.PeTimestamp = $br.ReadUInt32()
        $fs.Position = $peOff + 20
        $optSize = $br.ReadUInt16()
        $optStart = $peOff + 24
        $fs.Position = $optStart
        $magic = $br.ReadUInt16()
        # DataDirectory[6] = IMAGE_DIRECTORY_ENTRY_DEBUG
        $ddOffset = if ($magic -eq 0x20B) { $optStart + 112 } else { $optStart + 96 }
        $fs.Position = $ddOffset + (6 * 8)
        $debugRva = $br.ReadUInt32()
        $debugSize = $br.ReadUInt32()
        if ($debugRva -eq 0 -or $debugSize -lt 28) { return $info }

        $secStart = $optStart + $optSize
        $sections = @()
        for ($i = 0; $i -lt $numSections; $i++) {
            $fs.Position = $secStart + ($i * 40)
            $null = $br.ReadBytes(8)
            $vsize = $br.ReadUInt32()
            $va = $br.ReadUInt32()
            $rawSize = $br.ReadUInt32()
            $rawPtr = $br.ReadUInt32()
            $sections += [pscustomobject]@{ VA = $va; Size = [Math]::Max($vsize, $rawSize); RawPtr = $rawPtr }
        }
        $rvaToOff = {
            param([uint32]$rva)
            foreach ($s in $sections) {
                if ($rva -ge $s.VA -and $rva -lt ($s.VA + $s.Size)) {
                    return [int64]($s.RawPtr + ($rva - $s.VA))
                }
            }
            return -1L
        }
        $debugOff = & $rvaToOff $debugRva
        if ($debugOff -lt 0) { return $info }
        $entries = [int]($debugSize / 28)
        for ($i = 0; $i -lt $entries; $i++) {
            $fs.Position = $debugOff + ($i * 28)
            $null = $br.ReadUInt32() # Characteristics
            $null = $br.ReadUInt32() # TimeDateStamp
            $null = $br.ReadUInt16() # MajorVersion
            $null = $br.ReadUInt16() # MinorVersion
            $type = $br.ReadUInt32()
            $sizeOfData = $br.ReadUInt32()
            $null = $br.ReadUInt32() # AddressOfRawData
            $ptrRaw = $br.ReadUInt32()
            if ($type -eq 2 -and $sizeOfData -ge 24 -and $ptrRaw -gt 0) { # IMAGE_DEBUG_TYPE_CODEVIEW
                $fs.Position = $ptrRaw
                $cvSig = $br.ReadUInt32()
                if ($cvSig -eq 0x53445352) { # "RSDS"
                    $guidBytes = $br.ReadBytes(16)
                    $info.PdbGuid = ([guid]::new($guidBytes)).ToString('N').ToUpperInvariant()
                    $info.PdbAge = $br.ReadUInt32()
                    $nameLen = [Math]::Min(512, [int]($sizeOfData - 24))
                    $nameBytes = $br.ReadBytes($nameLen)
                    $zero = [Array]::IndexOf($nameBytes, [byte]0)
                    if ($zero -ge 0) { $nameLen = $zero }
                    $info.PdbName = [Text.Encoding]::UTF8.GetString($nameBytes, 0, $nameLen)
                    break
                }
            }
        }
    } finally {
        $br.Dispose()
        $fs.Dispose()
    }
    return $info
}

function Copy-QAFileAtomicVerified([string]$Source, [string]$Dest, [string]$ExpectedHash) {
    $parent = [IO.Path]::GetDirectoryName($Dest)
    [void][IO.Directory]::CreateDirectory($parent)
    $tmp = "$Dest.tmp-$([guid]::NewGuid().ToString('N'))"
    try {
        [IO.File]::Copy($Source, $tmp, $false)
        Assert-QAHash $tmp $ExpectedHash
        if ([IO.File]::Exists($Dest)) {
            # Pass a CLR null backup name. PowerShell can bind $null to an empty path.
            [IO.File]::Replace($tmp, $Dest, [System.Management.Automation.Language.NullString]::Value, $true)
        } else {
            [IO.File]::Move($tmp, $Dest)
        }
    } finally {
        if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) }
    }
}

function Save-QASymbols {
    param(
        [Parameter(Mandatory)][string]$Root,
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string]$ExePath,
        [Parameter(Mandatory)][string]$PdbPath,
        [string]$EvidenceDir = ''
    )
    if (![IO.File]::Exists($ExePath)) { throw "Game executable not found for symbol archival: $ExePath" }
    if (![IO.File]::Exists($PdbPath)) { throw "Game PDB not found for symbol archival: $PdbPath" }

    $cv = Get-QAPeCodeViewInfo $ExePath
    $exeHash = Get-QAHash $ExePath
    $pdbHash = Get-QAHash $PdbPath
    $pdbSize = [IO.FileInfo]::new($PdbPath).Length
    $exeSize = [IO.FileInfo]::new($ExePath).Length

    $symbolDir = Get-QAPath $Root "Symbols/$Label"
    $destPdb = Get-QAPath $symbolDir 'FPSGAME.pdb'
    Copy-QAFileAtomicVerified $PdbPath $destPdb $pdbHash

    $meta = [ordered]@{
        schema      = 1
        label       = $Label
        savedUtc    = [datetime]::UtcNow.ToString('o')
        exeSha256   = $exeHash
        exeSize     = $exeSize
        pdbSha256   = $pdbHash
        pdbSize     = $pdbSize
        peTimestamp = $cv.PeTimestamp
        pdbGuid     = $cv.PdbGuid
        pdbAge      = $cv.PdbAge
        pdbName     = $cv.PdbName
        localPdb    = $destPdb
    }
    $json = $meta | ConvertTo-Json -Depth 4
    $metaPath = Get-QAPath $symbolDir 'symbols.json'
    [IO.File]::WriteAllText($metaPath, $json, $qaUtf8)
    if ($EvidenceDir) {
        [void][IO.Directory]::CreateDirectory($EvidenceDir)
        [IO.File]::WriteAllText((Get-QAPath $EvidenceDir 'symbols.json'), $json, $qaUtf8)
    }
    Write-Host ("Symbols archived locally: {0} ({1:N1} MiB, GUID={2} Age={3})" -f $destPdb, ($pdbSize / 1MB), $cv.PdbGuid, $cv.PdbAge)
    return $meta
}

function Sync-QACurrentSymbols {
    param(
        [Parameter(Mandatory)][string]$Root,
        [Parameter(Mandatory)][string]$Label
    )
    $srcDir = Get-QAPath $Root "Symbols/$Label"
    $srcPdb = Get-QAPath $srcDir 'FPSGAME.pdb'
    $srcMeta = Get-QAPath $srcDir 'symbols.json'
    if (![IO.File]::Exists($srcPdb) -or ![IO.File]::Exists($srcMeta)) {
        Write-Warning "No local symbol archive for $Label under $srcDir; skipping Symbols/Current sync."
        return
    }
    $meta = Get-Content -LiteralPath $srcMeta -Raw | ConvertFrom-Json
    Assert-QAHash $srcPdb $meta.pdbSha256
    $curDir = Get-QAPath $Root 'Symbols/Current'
    $curPdb = Get-QAPath $curDir 'FPSGAME.pdb'
    $curMeta = Get-QAPath $curDir 'symbols.json'
    if (![IO.File]::Exists($curPdb) -or (Get-QAHash $curPdb) -ne $meta.pdbSha256) {
        Copy-QAFileAtomicVerified $srcPdb $curPdb $meta.pdbSha256
    }
    [IO.File]::WriteAllText($curMeta, (Get-Content -LiteralPath $srcMeta -Raw), $qaUtf8)
    Write-Host "Synced current local symbols to $curDir ($Label)."
}

function Archive-QASymbols {
    param(
        [Parameter(Mandatory)][string]$Root,
        [Parameter(Mandatory)][string]$ArchiveRoot,
        [Parameter(Mandatory)][string]$Label
    )
    $srcDir = Get-QAPath $Root "Symbols/$Label"
    $srcPdb = Get-QAPath $srcDir 'FPSGAME.pdb'
    $srcMeta = Get-QAPath $srcDir 'symbols.json'
    if (![IO.File]::Exists($srcPdb) -or ![IO.File]::Exists($srcMeta)) {
        Write-Warning "No local symbols found for $Label at $srcDir; skipping archive symbol copy."
        return
    }
    $meta = Get-Content -LiteralPath $srcMeta -Raw | ConvertFrom-Json
    Assert-QAHash $srcPdb $meta.pdbSha256
    $dstDir = Get-QAPath $ArchiveRoot "Symbols/$Label"
    $dstPdb = Get-QAPath $dstDir 'FPSGAME.pdb'
    $dstMeta = Get-QAPath $dstDir 'symbols.json'
    if ([IO.File]::Exists($dstPdb)) {
        Assert-QAHash $dstPdb $meta.pdbSha256
    } else {
        Copy-QAFileAtomicVerified $srcPdb $dstPdb $meta.pdbSha256
    }
    [IO.File]::WriteAllText($dstMeta, (Get-Content -LiteralPath $srcMeta -Raw), $qaUtf8)
    Write-Host "Backed up verified PDB symbols to $dstDir."
}
