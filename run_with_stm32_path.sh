#!/bin/bash
# This script sets up PYTHONPATH and runs Python scripts with stm32 module access

STM32_REPO="${STM32_REPO:-$HOME/stm32}"
export PYTHONPATH="$STM32_REPO/python:$PYTHONPATH"

python "$@"
