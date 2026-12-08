@echo off
rem nightly backup - python writes its own log; stderr goes to backup.err.log
set "PY=C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
"%PY%" "C:\Users\Administrator\.dsh\tools\backup.py" 1>> "C:\Users\Administrator\.dsh\backup\backup.stdout.log" 2>> "C:\Users\Administrator\.dsh\backup\backup.err.log"
