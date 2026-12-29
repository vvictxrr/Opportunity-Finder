@echo off
rem Opportunity Finder: double-click this file. Extra words such as --check are passed on.
rem Keep this file in plain English letters, and without blocks in round brackets: paths may contain them.
setlocal
chcp 65001 >nul
title Opportunity Finder
pushd "%~dp0"
if errorlevel 1 goto nofolder
set "PYTHONUTF8=1"

rem The newest Python can be too new for some parts, so ask for versions that are known to work first.
set "WANT=-3.13"
py %WANT% --version >nul 2>&1
if not errorlevel 1 goto withpy
set "WANT=-3.14"
py %WANT% --version >nul 2>&1
if not errorlevel 1 goto withpy
set "WANT=-3.12"
py %WANT% --version >nul 2>&1
if not errorlevel 1 goto withpy
set "WANT=-3.11"
py %WANT% --version >nul 2>&1
if not errorlevel 1 goto withpy
set "WANT=-3"
py %WANT% --version >nul 2>&1
if not errorlevel 1 goto withpy
python --version >nul 2>&1
if not errorlevel 1 goto withpython
goto nopython

:withpy
py %WANT% -m cmm.ui.launcher %*
goto done

:withpython
python -m cmm.ui.launcher %*
goto done

:done
set "RESULT=%errorlevel%"
if "%RESULT%"=="0" goto finish
echo.
echo The tool has stopped. If you did not expect that, read the lines above.
goto hold

:nopython
echo.
echo Python was not found on this computer.
echo 1. Open https://www.python.org/downloads/ and install Python 3.13.
echo 2. In the installer, tick "Add python.exe to PATH".
echo 3. Double-click start.bat again.
set "RESULT=1"
goto hold

:nofolder
echo The folder of this tool could not be opened. Copy it to your own disk, for example to Documents, and try again.
set "RESULT=1"
goto hold

:hold
echo.
if not defined CI pause

:finish
popd
exit /b %RESULT%
