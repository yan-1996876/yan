@echo off
rem recall.cmd - wrap session-recall.py with UTF-8 output.
rem usage: recall.cmd --search "keyword"   |  recall.cmd --list  |  recall.cmd --session session-65c6 --tail 20
set PYTHONIOENCODING=utf-8
set PY="C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
"%PY%" "C:\Users\Administrator\.dsh\tools\session-recall.py" %*
