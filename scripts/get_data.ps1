<#
.SYNOPSIS
    Downloads the PetFinder.my listing data into data\ with the Kaggle CLI (Windows PowerShell 5.1+).

.DESCRIPTION
    Before the first run:
      1. python -m pip install kaggle
      2. Sign in once:  python -m kaggle auth login
         (or create a token at https://www.kaggle.com/settings/api and set $env:KAGGLE_API_TOKEN)
      3. Accept the competition rules on the Kaggle website.

    The script tries the AI Fur Good starter data first. If that fails, it falls back to train.csv
    from the original PetFinder.my Adoption Prediction competition (you must have accepted that
    competition's rules too). Zip files are extracted and then deleted.

.PARAMETER Competition
    Kaggle competition to download. Defaults to $env:PAWSITIVE_COMPETITION, else petfinder-ai-fur-good.

.EXAMPLE
    .\scripts\get_data.ps1

.EXAMPLE
    .\scripts\get_data.ps1 -Competition petfinder-adoption-prediction
#>
[CmdletBinding()]
param(
    [string]$Competition = $(if ($env:PAWSITIVE_COMPETITION) { $env:PAWSITIVE_COMPETITION } else { "petfinder-ai-fur-good" })
)

# Native programs (python) report failure through $LASTEXITCODE, so each call is checked explicitly.
$repoRoot = Split-Path -Parent $PSScriptRoot
$dataDir = Join-Path $repoRoot "data"
Push-Location $repoRoot
try {
    New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

    python -m pip show kaggle | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "The Kaggle CLI is not installed. Run:  python -m pip install kaggle" -ForegroundColor Red
        exit 1
    }

    # "python -m kaggle" works even when pip's Scripts folder is not on PATH.
    Write-Host "Downloading data for '$Competition'..."
    python -m kaggle competitions download $Competition -p $dataDir
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Falling back to the original PetFinder.my Adoption Prediction data..." -ForegroundColor Yellow
        python -m kaggle competitions download petfinder-adoption-prediction -f train/train.csv -p $dataDir
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Download failed. Check that you are signed in (python -m kaggle auth login) and have accepted the competition rules on kaggle.com." -ForegroundColor Red
            exit 1
        }
    }

    Get-ChildItem -LiteralPath $dataDir -Filter *.zip | ForEach-Object {
        Write-Host "Extracting $($_.Name)..."
        Expand-Archive -LiteralPath $_.FullName -DestinationPath $dataDir -Force
        Remove-Item -LiteralPath $_.FullName
    }

    python -c "from pawsitive.data import find_listing_table; p = find_listing_table(); print('Listing table found:', p if p else 'NONE - check the starter files and set PAWSITIVE_DATA')"
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
