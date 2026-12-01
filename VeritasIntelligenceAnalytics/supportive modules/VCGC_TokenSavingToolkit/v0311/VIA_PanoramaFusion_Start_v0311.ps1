[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
& python -X utf8 (Join-Path $PSScriptRoot "VIA_PanoramaFusion_SuperEngine_v0311.py") @args
