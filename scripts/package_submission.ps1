param([string]$OutputPath = 'output/LOCCV_submission.zip')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$loccvRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$loccvArchivePath = [IO.Path]::GetFullPath((Join-Path $loccvRoot $OutputPath))
if (-not $loccvArchivePath.StartsWith($loccvRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Output must stay inside the repository.' }
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($loccvArchivePath)) | Out-Null
$loccvFiles = [Collections.Generic.List[IO.FileInfo]]::new()
$loccvSeen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)

function Add-LoccvFile([IO.FileInfo]$file) {
    if ($loccvSeen.Add($file.FullName)) { $loccvFiles.Add($file) }
}

$loccvDirectories = @(
    'backend','src','e2e','docs','scripts','.github',
    'output/pdf','output/slides',
    'artifacts/demo','artifacts/synthetic','artifacts/benchmark-v2'
)
foreach ($loccvDirectory in $loccvDirectories) {
    $loccvSource = Join-Path $loccvRoot $loccvDirectory
    if (Test-Path -LiteralPath $loccvSource) {
        Get-ChildItem -LiteralPath $loccvSource -File -Recurse | Where-Object {
            $_.FullName -notmatch '[\\/](__pycache__|node_modules|\.venv)[\\/]' -and $_.Extension -notin @('.pyc','.db','.log') -and $_.Name -notlike '.env*'
        } | ForEach-Object { Add-LoccvFile $_ }
    }
}

$loccvRootFiles = @(
    'README.md','PLAN.md','package.json','package-lock.json','index.html',
    'Dockerfile','render.yaml','alembic.ini','playwright.config.ts','vite.config.ts',
    'tsconfig.json','tsconfig.app.json','tsconfig.node.json','vitest.config.ts',
    '.env.example','.gitignore','.dockerignore',
    'output/San_pham_1_Phan_tich_su_can_thiet_LOCCV.docx',
    'output/San_pham_2_Bao_cao_san_pham_LOCCV.docx',
    'output/San_pham_3_Nhat_ky_su_dung_AI_LOCCV.docx',
    'output/Bao_cao_AI_Usage_Log_LOCCV.docx',
    'artifacts/ai_usage_transcript.json',
    'artifacts/evaluation.json','artifacts/final-verification.json',
    'artifacts/performance-before.json','artifacts/performance-after.json','artifacts/performance-public-db-after.json',
    'artifacts/frontend-desktop.png','artifacts/career-lab-desktop.png','artifacts/comparison-desktop.png',
    'artifacts/candidate-history.png','artifacts/recruiter-results.png','artifacts/rubric-matching.png',
    'artifacts/ai-verification.png','artifacts/ai-guide-mobile.png',
    'artifacts/mobile-search.png','artifacts/mobile-comparison.png','artifacts/recruiter-mobile.png','artifacts/review-cards-mobile.png'
)
foreach ($loccvFile in $loccvRootFiles) {
    $full = Join-Path $loccvRoot $loccvFile
    if (Test-Path -LiteralPath $full) { Add-LoccvFile (Get-Item -LiteralPath $full) }
}

$loccvStream = [IO.File]::Open($loccvArchivePath,[IO.FileMode]::Create)
$loccvArchive = [IO.Compression.ZipArchive]::new($loccvStream,[IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($loccvFile in $loccvFiles) {
        $loccvEntry = $loccvFile.FullName.Substring($loccvRoot.Length + 1).Replace('\','/')
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($loccvArchive,$loccvFile.FullName,$loccvEntry,[IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $loccvArchive.Dispose(); $loccvStream.Dispose() }
Write-Output "Created $loccvArchivePath with $($loccvFiles.Count) files."
