@echo off
REM This batch file sets up PYTHONPATH and runs Python scripts with stm32 module access

set "STM32_REPO=%STM32_REPO%"
if "%STM32_REPO%"=="" set "STM32_REPO=%USERPROFILE%\stm32"
set "PYTHONPATH=%STM32_REPO%\python;%PYTHONPATH%"

python %*
