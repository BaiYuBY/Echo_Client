"""
日志系统模块

提供统一的日志配置和管理功能。
"""

import os
import sys
from pathlib import Path
from typing import Optional
from loguru import logger
import json


def setup_logging(
    log_level: str = "INFO",
    log_dir: str = "logs",
    app_name: str = "cli_voice_client"
) -> None:
    """
    设置应用程序的日志系统
    
    Args:
        log_level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: 日志文件目录
        app_name: 应用程序名称
    """
    # 创建日志目录
    log_path = Path(log_dir)
    log_path.mkdir(exist_ok=True)
    
    # 移除默认的控制台处理器
    logger.remove()
    
    # 添加控制台输出 - 彩色格式
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        colorize=True
    )
    
    # 添加主日志文件 - 详细格式
    logger.add(
        log_path / f"{app_name}.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        encoding="utf-8"
    )
    
    # 添加错误日志文件
    logger.add(
        log_path / f"{app_name}_error.log",
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation="5 MB",
        retention="30 days",
        compression="zip",
        encoding="utf-8"
    )
    
    # 为各个模块创建专门的日志文件
    modules = ["audio", "vad", "whisper", "connection", "display", "queue"]
    for module in modules:
        logger.add(
            log_path / f"{module}.log",
            level="DEBUG",
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {message}",
            filter=lambda record, mod=module: record["name"].startswith(f"cli_client.{mod}"),
            rotation="5 MB",
            retention="3 days",
            compression="zip",
            encoding="utf-8"
        )


def get_logger(name: Optional[str] = None) -> "logger":
    """
    获取指定名称的日志记录器
    
    Args:
        name: 日志记录器名称，如果为None则使用调用者的模块名
        
    Returns:
        配置好的日志记录器
    """
    if name is None:
        # 自动获取调用者的模块名
        import inspect
        frame = inspect.currentframe().f_back
        name = frame.f_globals.get('__name__', 'unknown')
    
    return logger.bind(name=name)


def log_system_info():
    """记录系统信息"""
    import platform
    import psutil
    
    system_logger = get_logger("system")
    
    system_info = {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count": psutil.cpu_count(),
        "memory_total": f"{psutil.virtual_memory().total / (1024**3):.2f} GB",
        "disk_free": f"{psutil.disk_usage('/').free / (1024**3):.2f} GB"
    }
    
    system_logger.info("系统信息:")
    for key, value in system_info.items():
        system_logger.info(f"  {key}: {value}")


def log_config_info(config_data: dict, config_name: str):
    """
    记录配置信息
    
    Args:
        config_data: 配置数据字典
        config_name: 配置名称
    """
    config_logger = get_logger("config")
    config_logger.info(f"加载配置 {config_name}:")
    
    # 安全地记录配置，隐藏敏感信息
    safe_config = {}
    sensitive_keys = ["password", "token", "key", "secret"]
    
    for key, value in config_data.items():
        if any(sensitive in key.lower() for sensitive in sensitive_keys):
            safe_config[key] = "***"
        else:
            safe_config[key] = value
    
    config_logger.info(f"  {json.dumps(safe_config, indent=2, ensure_ascii=False)}")


class LoggerMixin:
    """
    日志记录器混入类
    
    为其他类提供便捷的日志记录功能。
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._logger = get_logger(self.__class__.__module__)
    
    @property
    def logger(self):
        """获取当前类的日志记录器"""
        return self._logger
    
    def log_method_call(self, method_name: str, **kwargs):
        """记录方法调用"""
        self._logger.debug(f"调用方法 {method_name}", **kwargs)
    
    def log_error(self, error: Exception, context: str = ""):
        """记录错误信息"""
        self._logger.error(f"错误 {context}: {str(error)}", exc_info=True)
    
    def log_performance(self, operation: str, duration: float):
        """记录性能信息"""
        self._logger.info(f"性能统计 - {operation}: {duration:.3f}秒")


# 创建默认的应用程序日志记录器
app_logger = get_logger("cli_voice_client")