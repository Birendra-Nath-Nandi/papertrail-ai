@echo off
setlocal EnableExtensions
title PaperTrail AI
cd /d "%~dp0"

echo.
echo   PaperTrail AI - local launcher
echo   -------------------------------
echo.

rem ---------- environment file ----------
if not exist ".env" (
  echo Creating .env from .env.example for local development ...
  powershell -NoProfile -Command "(Get-Content -Raw '.env.example') -replace 'host.docker.internal','127.0.0.1' | Set-Content '.env' -NoNewline"
  if errorlevel 1 (
    echo ERROR: could not create .env.
    pause
    exit /b 1
  )
)

findstr /R "^LLM_API_KEY=." ".env" >nul
if errorlevel 1 (
  echo WARNING: LLM_API_KEY is empty in .env.
  echo          The library and search still work, but AI answers will be disabled.
  echo.
)

rem ---------- database ----------
set "DOCKER_OK=0"
where docker >nul 2>&1
if not errorlevel 1 (
  docker info >nul 2>&1
  if not errorlevel 1 set "DOCKER_OK=1"
)
if "%DOCKER_OK%"=="0" if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
  echo Starting Docker Desktop ...
  start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
  powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(90); while((Get-Date) -lt $end){ docker info *> $null; if ($LASTEXITCODE -eq 0) { exit 0 }; Start-Sleep -Seconds 2 }; exit 1"
  if not errorlevel 1 set "DOCKER_OK=1"
)
if "%DOCKER_OK%"=="0" if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
  echo Starting Docker Desktop ...
  start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
  powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(90); while((Get-Date) -lt $end){ docker info *> $null; if ($LASTEXITCODE -eq 0) { exit 0 }; Start-Sleep -Seconds 2 }; exit 1"
  if not errorlevel 1 set "DOCKER_OK=1"
)
if "%DOCKER_OK%"=="1" (
  echo Starting PostgreSQL container ...
  docker compose up -d db
  if errorlevel 1 (
    echo ERROR: docker compose could not start the database.
    pause
    exit /b 1
  )
) else (
  echo Docker is not available. Checking for an existing PostgreSQL on port 5433 ...
)

echo Waiting for PostgreSQL on port 5433 ...
powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(60); while((Get-Date) -lt $end){ $c=New-Object Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1',5433); $c.Close(); exit 0 } catch { Start-Sleep -Milliseconds 750 } }; exit 1"
if errorlevel 1 (
  echo ERROR: PostgreSQL is not reachable on 127.0.0.1:5433.
  echo        Start Docker Desktop and run this file again, or fix DATABASE_URL in .env.
  pause
  exit /b 1
)

rem ---------- backend setup ----------
if not exist "backend\.venv\Scripts\python.exe" (
  echo Creating the Python virtual environment ...
  py -3.12 -m venv backend\.venv >nul 2>&1
  if errorlevel 1 python -m venv backend\.venv
  if errorlevel 1 (
    echo ERROR: Python 3.12+ is required. Install Python and try again.
    pause
    exit /b 1
  )
)

"backend\.venv\Scripts\python.exe" -c "import fastapi" >nul 2>&1
if errorlevel 1 (
  echo Installing backend dependencies ...
  "backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
  "backend\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
  if errorlevel 1 (
    echo ERROR: backend dependency installation failed.
    pause
    exit /b 1
  )
)

rem ---------- frontend setup ----------
where npm >nul 2>&1
if errorlevel 1 (
  echo ERROR: Node.js and npm are required. Install Node.js 20+ and try again.
  pause
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo Installing frontend dependencies ...
  pushd frontend
  call npm install
  if errorlevel 1 (
    popd
    echo ERROR: frontend dependency installation failed.
    pause
    exit /b 1
  )
  popd
)

rem ---------- migrations ----------
echo Applying database migrations ...
pushd backend
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
  popd
  echo ERROR: database migrations failed. Check DATABASE_URL in .env.
  pause
  exit /b 1
)
popd

rem ---------- services ----------
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul
if errorlevel 1 (
  echo Starting the backend on http://127.0.0.1:8000 ...
  start "PaperTrail API" /D "%~dp0backend" cmd /k "set PYTHONUTF8=1&& .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) else (
  echo Backend already running on port 8000.
)

netstat -ano | findstr ":5173 " | findstr "LISTENING" >nul
if errorlevel 1 (
  echo Starting the interface on http://localhost:5173 ...
  start "PaperTrail UI" /D "%~dp0frontend" cmd /k "npm run dev -- --host 127.0.0.1 --port 5173"
) else (
  echo Interface already running on port 5173.
)

echo Waiting for the API ...
powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(45); while((Get-Date) -lt $end){ $c=New-Object Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1',8000); $c.Close(); exit 0 } catch { Start-Sleep -Milliseconds 750 } }; exit 1"
if errorlevel 1 (
  echo WARNING: the API did not answer in time. Check the PaperTrail API window.
)

echo Waiting for the web interface ...
powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(45); while((Get-Date) -lt $end){ $c=New-Object Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1',5173); $c.Close(); exit 0 } catch { Start-Sleep -Milliseconds 750 } }; exit 1"
if errorlevel 1 (
  echo WARNING: the interface did not answer in time. Check the PaperTrail UI window.
  pause
  exit /b 1
)

netstat -ano | findstr ":31415 " | findstr "LISTENING" >nul
if errorlevel 1 (
  echo.
  echo NOTE: FreeLLMAPI is not listening on port 31415.
  echo       Open the FreeLLMAPI desktop app to enable AI answers and study guides.
  echo       Library upload, search, and citations work without it.
  echo.
)

echo.
echo Opening http://localhost:5173 ...
echo Create an account on first launch, or sign in if you already have one.
echo Close the two PaperTrail windows to stop the app.
echo.
start "" "http://localhost:5173"
powershell -NoProfile -Command "Start-Sleep -Seconds 1"
exit /b 0