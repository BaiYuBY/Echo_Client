@echo off
chcp 65001 >nul 2>&1
REM ============================================
REM CLI语音客户端 - 模型下载脚本 (Windows)
REM 调用Python脚本下载所有模型
REM ============================================

setlocal enabledelayedexpansion

set ENV_NAME=cli-voice-client

echo ============================================
echo CLI语音客户端 - 模型下载脚本
echo ============================================
echo.

REM 检查conda环境是否激活
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [错误] Python未找到，请先激活conda环境
    echo 运行: conda activate %ENV_NAME%
    pause
    exit /b 1
)

REM 检查Python脚本是否存在
if not exist "%~dp0download_all_models.py" (
    echo [错误] 找不到download_all_models.py脚本
    echo 请确保脚本在scripts目录中
    pause
    exit /b 1
)

REM 运行Python脚本
echo [信息] 正在运行模型下载脚本...
echo.
python "%~dp0download_all_models.py"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [错误] 脚本执行失败
    pause
    exit /b 1
)

echo.
pause

