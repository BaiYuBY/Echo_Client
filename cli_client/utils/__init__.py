"""
工具模块

提供日志、错误处理等通用功能。
"""

from .logging import setup_logging, get_logger
from .error_handler import (
    ErrorHandler, ErrorType, RecoveryAction, ErrorSeverity,
    ErrorInfo, RecoveryResult, BaseClientError, ConnectionError,
    AuthenticationError, NetworkError, DeviceError, AudioError,
    ProcessingError, ConfigError, SystemError, global_error_handler
)
from .system_recovery import SystemRecovery, ComponentStatus, global_system_recovery
from .error_monitoring import ErrorMonitor, ErrorPattern, ErrorAlert, global_error_monitor

__all__ = [
    "setup_logging", "get_logger", 
    "ErrorHandler", "ErrorType", "RecoveryAction", "ErrorSeverity",
    "ErrorInfo", "RecoveryResult", "BaseClientError", "ConnectionError",
    "AuthenticationError", "NetworkError", "DeviceError", "AudioError",
    "ProcessingError", "ConfigError", "SystemError", "global_error_handler",
    "SystemRecovery", "ComponentStatus", "global_system_recovery",
    "ErrorMonitor", "ErrorPattern", "ErrorAlert", "global_error_monitor"
]