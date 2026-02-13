#!/bin/bash
# ============================================
# CLI语音客户端 - 模型下载脚本 (Linux/Mac)
# 调用Python脚本下载所有模型
# ============================================

set -e

ENV_NAME="cli-voice-client"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_error() {
    echo -e "${RED}[错误]${NC} $1"
}

print_info() {
    echo -e "${GREEN}[信息]${NC} $1"
}

echo "============================================"
echo "CLI语音客户端 - 模型下载脚本"
echo "============================================"
echo

# 检查Python是否可用
if ! command -v python &> /dev/null && ! command -v python3 &> /dev/null; then
    print_error "Python未找到，请先激活conda环境"
    echo "运行: conda activate ${ENV_NAME}"
    exit 1
fi

# 确定Python命令
if command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
else
    PYTHON_CMD="python"
fi

# 检查Python脚本是否存在
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_PATH="${SCRIPT_DIR}/download_all_models.py"

if [ ! -f "$SCRIPT_PATH" ]; then
    print_error "找不到download_all_models.py脚本"
    echo "请确保脚本在scripts目录中"
    exit 1
fi

# 运行Python脚本
print_info "正在运行模型下载脚本..."
echo
$PYTHON_CMD "$SCRIPT_PATH"

exit_code=$?
if [ $exit_code -ne 0 ]; then
    echo
    print_error "脚本执行失败"
    exit $exit_code
fi

