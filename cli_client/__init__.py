"""
CLI Voice Client - 命令行语音客户端

一个整合了现有client和VAD功能的命令行应用程序，提供完整的语音交互体验。
"""

__version__ = "1.0.0"
__author__ = "CLI Voice Client Team"

# 导出主要组件
from .main import CLIVoiceClient

__all__ = ["CLIVoiceClient"]