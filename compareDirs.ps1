$a = "Z:\MSFS2020\Airports\Airport Charts - OK\"
$b = "Z:\MSFS2020\Airports\Airport Charts\"

$aRoot = [System.IO.Path]::GetFullPath($a)
$bRoot = [System.IO.Path]::GetFullPath($b)

$filesA = @{}
Get-ChildItem -LiteralPath $aRoot -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($aRoot.Length).TrimStart('\')
    $filesA[$rel] = $_
}

$filesB = @{}
Get-ChildItem -LiteralPath $bRoot -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($bRoot.Length).TrimStart('\')
    $filesB[$rel] = $_
}

$okCount = 0
$diffCount = 0
$missingCount = 0
$extraCount = 0

foreach ($rel in ($filesA.Keys | Sort-Object)) {
    $fileA = $filesA[$rel]
    if (-not $filesB.ContainsKey($rel)) {
        "$rel -> MISSING"
        $missingCount++
        continue
    }

    $fileB = $filesB[$rel]
    if ($fileA.Length -ne $fileB.Length) {
        "$rel -> DIFF (size)"
        $diffCount++
        continue
    }

    $h1 = (Get-FileHash -LiteralPath $fileA.FullName -Algorithm SHA256).Hash
    $h2 = (Get-FileHash -LiteralPath $fileB.FullName -Algorithm SHA256).Hash
    if ($h1 -ne $h2) {
        "$rel -> DIFF"
        $diffCount++
    } else {
        # "$rel -> OK"
        $okCount++
    }
}

foreach ($rel in ($filesB.Keys | Sort-Object)) {
    if (-not $filesA.ContainsKey($rel)) {
        "$rel -> EXTRA"
        $extraCount++
    }
}

"`nSummary: OK=$okCount | DIFF=$diffCount | MISSING=$missingCount | EXTRA=$extraCount"

Pause