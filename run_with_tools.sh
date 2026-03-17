#!/bin/bash
# This script sets up PATH to include the flasher binary and stm32 module, then runs Python scripts

STM32_REPO="${STM32_REPO:-$HOME/stm32}"
export PATH="$STM32_REPO/target/release:$PATH"
export PYTHONPATH="$STM32_REPO/python:$PYTHONPATH"

python "$@"
