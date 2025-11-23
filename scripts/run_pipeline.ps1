Param()

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Join-Path $Root ".." | Resolve-Path
$Dev = Join-Path $Root "dev"
$Prod = Join-Path $Root "prod"
$Logs = Join-Path $Root "logs"
$Pipeline = Join-Path $Root "pipeline\cademycode_pipeline.py"
$Changelog = Join-Path $Dev "changelog.csv"
$CleanDb = Join-Path $Dev "cademycode_clean.db"
$AnalyticsCsv = Join-Path $Dev "cademycode_analytics.csv"

New-Item -ItemType Directory -Force -Path $Logs, $Prod | Out-Null

Write-Host "Running pipeline..."
python $Pipeline `
  --src-db "$Dev\cademycode.db" `
  --clean-db "$CleanDb" `
  --out-csv "$AnalyticsCsv" `
  --changelog "$Changelog" `
  --log-dir "$Logs"

Write-Host "Pipeline completed."

if (!(Test-Path $Changelog)) {
  Write-Error "ERROR: changelog not found at $Changelog"
  exit 1
}

$LastLine = Get-Content $Changelog | Select-Object -Last 1
$LastNotes = ($LastLine -split ",")[-1]

if ($LastNotes -match "FAILED") {
  Write-Host "❌ Pipeline failed. Skipping promotion."
  exit 1
}

Write-Host "✔ Pipeline succeeded. Promoting to prod/..."
Copy-Item $CleanDb $Prod -Force
Copy-Item $AnalyticsCsv $Prod -Force
Copy-Item $Changelog $Prod -Force
if (Test-Path "$Logs\pipeline.log") { Copy-Item "$Logs\pipeline.log" $Prod\pipeline.log -Force }

Write-Host "✔ Promotion complete: $Prod"
