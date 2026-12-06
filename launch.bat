@echo off
cd /d "%~dp0"

echo Mise a jour de MigrationTool...
git pull --ff-only
if errorlevel 1 goto error

echo Verification des dependances...
py -3 -m pip install -r requirements-crypto.txt -r requirements-codex.txt
if errorlevel 1 goto error

echo Lancement de MigrationTool...
py -3 -m migrationtool
if errorlevel 1 goto error
exit /b 0

:error
echo Une erreur est survenue.
pause