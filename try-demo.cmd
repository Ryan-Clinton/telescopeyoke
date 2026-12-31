@echo off
rem Double-click this to try TelescopeYoke on Windows with a pretend telescope.
rem It installs the Python libraries it needs, and Python itself if you say yes
rem to it, then opens TelescopeYoke (demo). Nothing real is
rem connected or moved. The window stays open if something goes wrong.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Demo
if errorlevel 1 pause
