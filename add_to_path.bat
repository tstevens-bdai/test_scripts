@echo off
REM Add the flasher binary directory to user PATH

set "STM32_REPO=%STM32_REPO%"
if "%STM32_REPO%"=="" set "STM32_REPO=%USERPROFILE%\stm32"
setx PATH "%STM32_REPO%\target\release;%PATH%"

echo.
echo ✓ Added flasher binary directory to PATH
echo.
echo You may need to restart your terminal for the change to take effect.
pause
