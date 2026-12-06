param([string]$OutputPath = 'output/LOCCV_submission.zip')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$loccvRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$loccvArchivePath = [IO.Path]::GetFullPath((Join-Path $loccvRoot $OutputPath))
if (-not $loccvArchivePath.StartsWith($loccvRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Output must stay inside the repository.' }
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($loccvArchivePath)) | Out-Null
$loccvFiles = [Collections.Generic.List[IO.FileInfo]]::new()
$loccvDirectories = @('backend','src','e2e','docs','scripts','.github','output/pdf','artifacts/demo','artifacts/synthetic','artifacts/benchmark-v2')
foreach ($loccvDirectory in $loccvDirectories) {
    $loccvSource = Join-Path $loccvRoot $loccvDirectory
    if (Test-Path -LiteralPath $loccvSource) {
        Get-ChildItem -LiteralPath $loccvSource -File -Recurse | Where-Object {
            $_.FullName -notmatch '[\\/](__pycache__|node_modules|\.venv)[\\/]' -and $_.Extension -notin @('.pyc','.db','.log') -and $_.Name -notlike '.env*'
        } | ForEach-Object { $loccvFiles.Add($_) }
    }
}
$loccvRootFiles = @('README.md','PLAN.md','package.json','package-lock.json','index.html','Dockerfile','render.yaml','alembic.ini','playwright.config.ts','vite.config.ts','tsconfig.json','tsconfig.app.json','tsconfig.node.json','vitest.config.ts','.env.example','.gitignore','.dockerignore','artifacts/evaluation.json','artifacts/final-verification.json','artifacts/performance-before.json','artifacts/performance-after.json','artifacts/performance-public-db-after.json','artifacts/frontend-desktop.png','artifacts/career-lab-desktop.png','artifacts/comparison-desktop.png','artifacts/candidate-history.png','artifacts/recruiter-results.png','artifacts/rubric-matching.png','artifacts/mobile-search.png','artifacts/mobile-comparison.png','artifacts/recruiter-mobile.png','artifacts/review-cards-mobile.png')
foreach ($loccvFile in $loccvRootFiles) { if (Test-Path -LiteralPath (Join-Path $loccvRoot $loccvFile)) { $loccvFiles.Add((Get-Item -LiteralPath (Join-Path $loccvRoot $loccvFile))) } }
$loccvStream = [IO.File]::Open($loccvArchivePath,[IO.FileMode]::Create)
$loccvArchive = [IO.Compression.ZipArchive]::new($loccvStream,[IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($loccvFile in $loccvFiles) {
        $loccvEntry = $loccvFile.FullName.Substring($loccvRoot.Length + 1).Replace('\','/')
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($loccvArchive,$loccvFile.FullName,$loccvEntry,[IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $loccvArchive.Dispose(); $loccvStream.Dispose() }
Write-Output "Created $loccvArchivePath with $($loccvFiles.Count) files."
