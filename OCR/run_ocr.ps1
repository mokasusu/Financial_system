<#
.SYNOPSIS
Khoi dong Financial Health OCR API bang dung moi truong ao OCR\.venv (ho tro GPU CUDA).
Co the chay tu thu muc goc (.\OCR\run_ocr.ps1) hoac ben trong thu muc OCR (.\run_ocr.ps1).
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$ocrDir = $PSScriptRoot
$venvPython = Join-Path $ocrDir ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "[ERROR] Khong tim thay $venvPython" -ForegroundColor Red
    Write-Host "Hay tao moi truong ao va cai thu vien truoc:" -ForegroundColor Yellow
    Write-Host "  cd OCR"
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    exit 1
}

# Kiem tra xem cong da bi chiem hay chua
$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    $pids = ($listening | Select-Object -ExpandProperty OwningProcess -Unique) -join ", "
    Write-Host "[WARN] Cong $Port dang duoc su dung boi PID: $pids. Hay tat tien trinh cu truoc khi chay lai." -ForegroundColor Yellow
    exit 1
}

$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = "True"

Write-Host "[OCR] Python: $venvPython" -ForegroundColor Cyan
& $venvPython -c "import paddle; cuda = paddle.device.is_compiled_with_cuda(); count = paddle.device.cuda.device_count() if cuda else 0; print(f'[OCR] Paddle {paddle.__version__} | CUDA: {cuda} | GPU count: {count}')"

Push-Location $ocrDir
try {
    & $venvPython -m uvicorn app:app --host $BindHost --port $Port
} finally {
    Pop-Location
}
