@echo off
setlocal EnableDelayedExpansion
title News Card Automation

echo.
echo  ================================================
echo    News Card Automation
echo  ================================================
echo.

:: ──────────────────────────────────────────────────────────────────────────────
:: If setup was already done before, skip straight to running the app
:: ──────────────────────────────────────────────────────────────────────────────
if exist "%~dp0.setup_done" goto :run

echo  [First-time setup - this only runs once, please wait]
echo.

:: ──────────────────────────────────────────────────────────────────────────────
:: STEP 1 - Install Python if missing
:: ──────────────────────────────────────────────────────────────────────────────
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [1/5] Python not found. Downloading Python 3.12...
    powershell -NoProfile -Command ^
        "Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile '%TEMP%\py_setup.exe' -UseBasicParsing"
    echo  [1/5] Installing Python...
    "%TEMP%\py_setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_launcher=0
    del "%TEMP%\py_setup.exe" >nul 2>&1

    :: Refresh PATH from registry so python is usable right now
    for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('PATH','Machine')"`) do set "MACHINE_PATH=%%i"
    for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('PATH','User')"`) do set "USER_PATH=%%i"
    set "PATH=!MACHINE_PATH!;!USER_PATH!"

    python --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo.
        echo  [ERROR] Python could not be found after install.
        echo  Please restart this script once and it will work.
        pause & exit /b 1
    )
    echo  [1/5] Python installed successfully.
) else (
    echo  [1/5] Python already installed.
)

:: ──────────────────────────────────────────────────────────────────────────────
:: STEP 2 - Install Node.js if missing
:: ──────────────────────────────────────────────────────────────────────────────
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [2/5] Node.js not found. Downloading Node.js...
    powershell -NoProfile -Command ^
        "Invoke-WebRequest 'https://nodejs.org/dist/v22.11.0/node-v22.11.0-x64.msi' -OutFile '%TEMP%\node_setup.msi' -UseBasicParsing"
    echo  [2/5] Installing Node.js...
    msiexec /i "%TEMP%\node_setup.msi" /quiet /norestart ADDLOCAL=ALL
    del "%TEMP%\node_setup.msi" >nul 2>&1

    :: Refresh PATH
    for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('PATH','Machine')"`) do set "MACHINE_PATH=%%i"
    set "PATH=!MACHINE_PATH!;!PATH!"

    node --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo.
        echo  [ERROR] Node.js could not be found after install.
        echo  Please restart this script once and it will work.
        pause & exit /b 1
    )
    echo  [2/5] Node.js installed successfully.
) else (
    echo  [2/5] Node.js already installed.
)

:: ──────────────────────────────────────────────────────────────────────────────
:: STEP 3 - Install Python packages
:: ──────────────────────────────────────────────────────────────────────────────
echo  [3/5] Installing Python packages (requests, playwright, telethon...)
python -m pip install --upgrade pip -q
python -m pip install requests beautifulsoup4 playwright telethon -q
if %errorlevel% neq 0 (
    echo  [ERROR] Failed to install Python packages.
    pause & exit /b 1
)
echo  [3/5] Python packages installed.

:: ──────────────────────────────────────────────────────────────────────────────
:: STEP 4 - Install Playwright Chromium browser
:: ──────────────────────────────────────────────────────────────────────────────
echo  [4/5] Downloading Chromium browser (around 300 MB, only needed once)...
python -m playwright install chromium
if %errorlevel% neq 0 (
    echo  [ERROR] Failed to install Playwright browser.
    pause & exit /b 1
)
echo  [4/5] Chromium browser ready.

:: ──────────────────────────────────────────────────────────────────────────────
:: STEP 5 - Install Node.js packages for the frontend
:: ──────────────────────────────────────────────────────────────────────────────
echo  [5/5] Installing frontend packages (npm install)...
pushd "%~dp0news_app"
call npm install --silent
if %errorlevel% neq 0 (
    echo  [ERROR] npm install failed.
    popd
    pause & exit /b 1
)
popd
echo  [5/5] Frontend packages installed.

:: Mark setup as done so this whole block is skipped next time
echo done > "%~dp0.setup_done"

echo.
echo  ================================================
echo   Setup complete! Starting the app now...
echo  ================================================
echo.

:: ──────────────────────────────────────────────────────────────────────────────
:: RUN THE APP
:: ──────────────────────────────────────────────────────────────────────────────
:run
python "%~dp0make_news_card.py"

echo.
echo  App stopped. Press any key to close this window...
pause >nul
