# Start PrintAble: the API and the website together on http://127.0.0.1:8765
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m uvicorn server.main:app --host 127.0.0.1 --port 8765
