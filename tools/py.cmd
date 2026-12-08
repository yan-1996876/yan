@echo off
rem py.cmd -- this machine's `python` is the Microsoft Store stub (rc=9009);
rem point at the interpreter bundled with DSH instead.
rem Prefer the live runtime; never pick *.previous (upgrade leftovers).
rem usage: py.cmd script.py args...
setlocal
set "PY="
if exist "%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" (
  set "PY=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
)
if not defined PY (
  for /d %%D in ("%USERPROFILE%\.dsh\dsh-runtimes\*") do (
    echo %%~nxD | findstr /i /e ".previous" >nul || if exist "%%D\dependencies\python\python.exe" set "PY=%%D\dependencies\python\python.exe"
  )
)
if not defined PY set "PY=python"
"%PY%" %*
exit /b %ERRORLEVEL%
