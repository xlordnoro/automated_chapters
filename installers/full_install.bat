@echo off
SETLOCAL ENABLEDELAYEDEXPANSION
:beginning
cls
echo. -----------------------------------------------------------------------------
echo                        Noro's Automated Chapters Installer
echo. -----------------------------------------------------------------------------
echo - Install                                                       (Press 01)
echo - Add ffmpeg to system path (requires admin rights)             (Press 02)
echo - Add makechapters to system path (requires admin rights)       (Press 03)
echo - Exit                                                          (Press 04)
echo.
set /p query= What mode do you want to select:
IF %query%==01 CALL:install
IF %query%==02 CALL:addpath
IF %query%==03 CALL:addpathmakechapters
IF %query%==04 CALL:Exit
GOTO:EOF

:install
:: -------------------------------
:: Variables
:: -------------------------------
SET "FFMPEG_URL=https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl-shared.zip"
SET "FFMPEG_ZIP=ffmpeg.zip"
SET "PS=powershell -NoProfile -ExecutionPolicy Bypass -Command"

:: ----------------------------------
:: Downloading VC redist
:: ----------------------------------
echo Downloading VC redist...
powershell -Command "Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile 'vc_redist.x64.exe'"

:: -------------------------------
:: Detect latest Python version
:: -------------------------------
echo Detecting latest Python version...
for /f "usebackq tokens=*" %%V in (`
  %PS% ^
    "$u='https://www.python.org/downloads/windows/';" ^
    "$h=Invoke-WebRequest -UseBasicParsing $u;" ^
    "$m=[regex]::Match($h.Content,'Latest Python 3 Release - Python (?<v>\d+\.\d+\.\d+)');" ^
    "if($m.Success){ $m.Groups['v'].Value }"
`) do set "PYVER=%%V"

if not defined PYVER (
    echo [ERROR] Could not detect latest Python version.
    exit /b 1
)

SET "PYTHON_URL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe"
SET "PYTHON_EXE=python-%PYVER%-amd64.exe"

echo Latest Python version detected: %PYVER%

:: -------------------------------
:: Download Python
:: -------------------------------
IF NOT EXIST "%PYTHON_EXE%" (
    echo Downloading Python %PYVER%...
    %PS% "Invoke-WebRequest -UseBasicParsing -Uri '%PYTHON_URL%' -OutFile '%PYTHON_EXE%'"
)

IF NOT EXIST "%PYTHON_EXE%" (
    echo [ERROR] Failed to download Python installer.
    exit /b 2
)

:: -------------------------------
:: Install Python silently (per-user, default AppData location)
:: -------------------------------
echo Installing Python %PYVER%...
"%PYTHON_EXE%" /quiet PrependPath=1

:: -------------------------------
:: Locate installed Python directory
:: -------------------------------
set "PYDIR="
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do set "PYDIR=%%D"

if not defined PYDIR (
    echo [ERROR] Could not find installed Python directory.
    exit /b 3
)

:: Refresh PATH for this session
set "PATH=%LocalAppData%\Programs\Python\Python313;%LocalAppData%\Programs\Python\Python313\Scripts;%LocalAppData%\Programs\Python\Python314;%LocalAppData%\Programs\Python\Python314\Scripts;%PATH%"

echo Python installed at: %PYDIR%

:: -------------------------------
:: Upgrade pip and install packages
:: -------------------------------
echo Upgrading pip...
python -m ensurepip --upgrade
python -m pip install --upgrade pip

echo Installing Python packages: requests, librosa, soundfile, numpy...
pip install --no-cache-dir requests librosa soundfile numpy

:: -------------------------------
:: Download FFmpeg
:: -------------------------------
IF NOT EXIST "%FFMPEG_ZIP%" (
    echo Downloading FFmpeg...
    %PS% "Invoke-WebRequest -UseBasicParsing -Uri '%FFMPEG_URL%' -OutFile '%FFMPEG_ZIP%'"
)

:: -------------------------------
:: Extract FFmpeg
:: -------------------------------
echo Extracting FFmpeg...
%PS% "Expand-Archive -Path '%FFMPEG_ZIP%' -DestinationPath 'ffmpeg-temp' -Force"

:: Move binaries to C:\ffmpeg
IF NOT EXIST "C:\ffmpeg" mkdir C:\ffmpeg
xcopy /E /I /Y "ffmpeg-temp\ffmpeg-master-latest-win64-gpl-shared\bin\*" "C:\ffmpeg\"

:: Clean up
echo Cleaning up...
rd /S /Q ffmpeg-temp
del /Q "%FFMPEG_ZIP%"
del /Q "%PYTHON_EXE%"
del /Q vc_redist.x64.exe

echo.
echo "Run the next script as admin to add ffmpeg to your system PATH"
echo "Lastly, reboot your system to ensure that the vcdist files are reloaded correctly before running the chapter scripts."
python --version
python -c "import soxr; print(soxr.__version__)"
pause
GOTO:EOF

:addpath
:: Run as Administrator only
>nul 2>&1 net session
if %errorlevel% neq 0 (
    echo Requesting Administrator privileges...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)
echo Adding FFmpeg to system PATH...
setx /M PATH "%PATH%;C:\ffmpeg"
echo FFmpeg added to system PATH.
pause
GOTO:Exit

:addpathmakechapters
:: Run as Administrator only
:: Specify the folder containing the makechapters.bat file, not the file itself.
>nul 2>&1 net session
if %errorlevel% neq 0 (
    echo Requesting Administrator privileges...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)
echo Adding makechapters to system PATH...
setx /M PATH "%PATH%;C:\path\to\folder\containing\makechapters"
echo makechapters added to system PATH.
pause
GOTO:Exit

:Exit
exit
GOTO:EOF
