"""
错误处理模块

提供统一的错误处理和恢复机制。
"""

import time
from enum import Enum
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass, field
from .logging import get_logger


class ErrorType(Enum):
    """错误类型枚举"""
    DEVICE_ERROR = "device_error"
    CONNECTION_ERROR = "connection_error"
    PROCESSING_ERROR = "processing_error"
    CONFIG_ERROR = "config_error"
    SYSTEM_ERROR = "system_error"
    AUDIO_ERROR = "audio_error"
    NETWORK_ERROR = "network_error"
    AUTHENTICATION_ERROR = "authentication_error"


class RecoveryAction(Enum):
    """恢复动作枚举"""
    RETRY = "retry"
    SKIP = "skip"
    RESET = "reset"
    SHUTDOWN = "shutdown"
    USER_INPUT = "user_input"
    RESTART_COMPONENT = "restart_component"
    USE_DEFAULT = "use_default"
    CONTINUE = "continue"


class ErrorSeverity(Enum):
    """错误严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# 自定义异常类
class BaseClientError(Exception):
    """客户端基础异常类"""
    def __init__(self, message: str, details: Optional[str] = None, 
                 error_code: Optional[str] = None):
        super().__init__(message)
        self.details = details
        self.error_code = error_code
        self.timestamp = time.time()


class ConnectionError(BaseClientError):
    """连接错误异常"""
    pass


class AuthenticationError(BaseClientError):
    """认证错误异常"""
    pass


class NetworkError(BaseClientError):
    """网络错误异常"""
    pass


class DeviceError(BaseClientError):
    """设备错误异常"""
    pass


class AudioError(BaseClientError):
    """音频错误异常"""
    pass


class ProcessingError(BaseClientError):
    """处理错误异常"""
    pass


class ConfigError(BaseClientError):
    """配置错误异常"""
    pass


class SystemError(BaseClientError):
    """系统错误异常"""
    pass


@dataclass
class ErrorInfo:
    """错误信息"""
    error_type: ErrorType
    message: str
    details: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    recovery_action: Optional[RecoveryAction] = None
    severity: ErrorSeverity = ErrorSeverity.MEDIUM
    error_code: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    retry_count: int = 0
    max_retries: int = 3
    user_message: Optional[str] = None


@dataclass
class RecoveryResult:
    """恢复结果"""
    success: bool
    action_taken: RecoveryAction
    message: str
    retry_suggested: bool = False
    user_input_required: bool = False


class ErrorHandler:
    """增强的错误处理器"""
    
    def __init__(self):
        """初始化错误处理器"""
        self.logger = get_logger(__name__)
        self._error_callbacks: Dict[ErrorType, Callable] = {}
        self._recovery_strategies: Dict[ErrorType, RecoveryAction] = {
            ErrorType.DEVICE_ERROR: RecoveryAction.USER_INPUT,
            ErrorType.CONNECTION_ERROR: RecoveryAction.RETRY,
            ErrorType.PROCESSING_ERROR: RecoveryAction.SKIP,
            ErrorType.CONFIG_ERROR: RecoveryAction.USE_DEFAULT,
            ErrorType.SYSTEM_ERROR: RecoveryAction.SHUTDOWN,
            ErrorType.AUDIO_ERROR: RecoveryAction.RESTART_COMPONENT,
            ErrorType.NETWORK_ERROR: RecoveryAction.RETRY,
            ErrorType.AUTHENTICATION_ERROR: RecoveryAction.USER_INPUT
        }
        self._error_history: List[ErrorInfo] = []
        self._max_history = 100
        self._display_manager = None
        
        # 用户友好的错误消息映射
        self._user_messages = {
            ErrorType.DEVICE_ERROR: "音频设备出现问题，请检查设备连接或选择其他设备",
            ErrorType.CONNECTION_ERROR: "无法连接到服务器，请检查网络连接和服务器配置",
            ErrorType.PROCESSING_ERROR: "语音处理出现问题，将跳过当前处理并继续",
            ErrorType.CONFIG_ERROR: "配置文件有问题，将使用默认配置",
            ErrorType.AUDIO_ERROR: "音频播放出现问题，将重启音频组件",
            ErrorType.NETWORK_ERROR: "网络连接不稳定，正在尝试重新连接",
            ErrorType.AUTHENTICATION_ERROR: "身份验证失败，请检查认证信息",
            ErrorType.SYSTEM_ERROR: "系统出现严重错误，需要重启应用程序"
        }
    
    def set_display_manager(self, display_manager):
        """设置显示管理器用于用户交互"""
        self._display_manager = display_manager
        self.logger.debug("设置显示管理器")
    
    def register_callback(self, error_type: ErrorType, callback: Callable):
        """
        注册错误回调函数
        
        Args:
            error_type: 错误类型
            callback: 回调函数
        """
        self._error_callbacks[error_type] = callback
        self.logger.debug(f"注册错误回调: {error_type}")
    
    def _determine_severity(self, error_type: ErrorType, error: Exception) -> ErrorSeverity:
        """确定错误严重程度"""
        if error_type == ErrorType.SYSTEM_ERROR:
            return ErrorSeverity.CRITICAL
        elif error_type in [ErrorType.CONNECTION_ERROR, ErrorType.DEVICE_ERROR]:
            return ErrorSeverity.HIGH
        elif error_type in [ErrorType.AUDIO_ERROR, ErrorType.NETWORK_ERROR]:
            return ErrorSeverity.MEDIUM
        else:
            return ErrorSeverity.LOW
    
    def _generate_user_message(self, error_info: ErrorInfo) -> str:
        """生成用户友好的错误消息"""
        base_message = self._user_messages.get(error_info.error_type, "发生未知错误")
        
        if error_info.retry_count > 0:
            base_message += f" (重试次数: {error_info.retry_count}/{error_info.max_retries})"
        
        if error_info.details:
            base_message += f"\n详细信息: {error_info.details}"
            
        return base_message
    
    def handle_error(self, error: Exception, error_type: ErrorType, 
                    context: Optional[Dict[str, Any]] = None) -> ErrorInfo:
        """
        处理错误
        
        Args:
            error: 异常对象
            error_type: 错误类型
            context: 错误上下文信息
            
        Returns:
            错误信息对象
        """
        # 创建错误信息
        error_info = ErrorInfo(
            error_type=error_type,
            message=str(error),
            details=getattr(error, 'details', None),
            context=context or {},
            recovery_action=self._recovery_strategies.get(error_type),
            severity=self._determine_severity(error_type, error),
            error_code=getattr(error, 'error_code', None)
        )
        
        # 生成用户友好消息
        error_info.user_message = self._generate_user_message(error_info)
        
        # 记录错误历史
        self._add_to_history(error_info)
        
        # 记录错误日志
        if error_info.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(
                f"错误处理 - 类型: {error_type.value}, "
                f"严重程度: {error_info.severity.value}, "
                f"消息: {error_info.message}, "
                f"恢复动作: {error_info.recovery_action.value if error_info.recovery_action else 'None'}"
            )
        else:
            self.logger.error(
                f"错误处理 - 类型: {error_type.value}, "
                f"严重程度: {error_info.severity.value}, "
                f"消息: {error_info.message}, "
                f"恢复动作: {error_info.recovery_action.value if error_info.recovery_action else 'None'}"
            )
        
        # 显示用户友好的错误消息
        if self._display_manager:
            self._display_manager.show_error(error_info.user_message)
        
        # 调用注册的回调函数
        if error_type in self._error_callbacks:
            try:
                self._error_callbacks[error_type](error_info)
            except Exception as callback_error:
                self.logger.error(f"错误回调执行失败: {callback_error}")
        
        return error_info
    
    def _add_to_history(self, error_info: ErrorInfo):
        """添加错误到历史记录"""
        self._error_history.append(error_info)
        if len(self._error_history) > self._max_history:
            self._error_history.pop(0)
    
    def attempt_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """
        尝试错误恢复
        
        Args:
            error_info: 错误信息
            
        Returns:
            恢复结果
        """
        if not error_info.recovery_action:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.SKIP,
                message="没有可用的恢复策略"
            )
        
        try:
            if error_info.recovery_action == RecoveryAction.RETRY:
                return self._handle_retry_recovery(error_info)
            elif error_info.recovery_action == RecoveryAction.USER_INPUT:
                return self._handle_user_input_recovery(error_info)
            elif error_info.recovery_action == RecoveryAction.USE_DEFAULT:
                return self._handle_default_recovery(error_info)
            elif error_info.recovery_action == RecoveryAction.RESTART_COMPONENT:
                return self._handle_restart_recovery(error_info)
            elif error_info.recovery_action == RecoveryAction.SKIP:
                return self._handle_skip_recovery(error_info)
            elif error_info.recovery_action == RecoveryAction.SHUTDOWN:
                return self._handle_shutdown_recovery(error_info)
            else:
                return RecoveryResult(
                    success=False,
                    action_taken=error_info.recovery_action,
                    message=f"未实现的恢复策略: {error_info.recovery_action}"
                )
        except Exception as recovery_error:
            self.logger.error(f"恢复过程中发生错误: {recovery_error}")
            return RecoveryResult(
                success=False,
                action_taken=error_info.recovery_action,
                message=f"恢复失败: {recovery_error}"
            )
    
    def _handle_retry_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理重试恢复"""
        if error_info.retry_count >= error_info.max_retries:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RETRY,
                message=f"已达到最大重试次数 ({error_info.max_retries})",
                user_input_required=True
            )
        
        error_info.retry_count += 1
        self.logger.info(f"尝试重试 ({error_info.retry_count}/{error_info.max_retries})")
        
        return RecoveryResult(
            success=True,
            action_taken=RecoveryAction.RETRY,
            message=f"正在进行第 {error_info.retry_count} 次重试",
            retry_suggested=True
        )
    
    def _handle_user_input_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理需要用户输入的恢复"""
        if not self._display_manager:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.USER_INPUT,
                message="无法获取用户输入，缺少显示管理器"
            )
        
        # 根据错误类型提供不同的用户选项
        if error_info.error_type == ErrorType.DEVICE_ERROR:
            options = ["重新选择设备", "使用默认设备", "退出程序"]
            choice = self._display_manager.prompt_user_choice(
                "音频设备出现问题，请选择处理方式：", options
            )
            
            if choice == 0:  # 重新选择设备
                return RecoveryResult(
                    success=True,
                    action_taken=RecoveryAction.USER_INPUT,
                    message="用户选择重新选择设备",
                    user_input_required=True
                )
            elif choice == 1:  # 使用默认设备
                return RecoveryResult(
                    success=True,
                    action_taken=RecoveryAction.USE_DEFAULT,
                    message="用户选择使用默认设备"
                )
            else:  # 退出程序
                return RecoveryResult(
                    success=False,
                    action_taken=RecoveryAction.SHUTDOWN,
                    message="用户选择退出程序"
                )
        
        elif error_info.error_type == ErrorType.CONNECTION_ERROR:
            options = ["重试连接", "修改连接配置", "退出程序"]
            choice = self._display_manager.prompt_user_choice(
                "连接失败，请选择处理方式：", options
            )
            
            if choice == 0:  # 重试连接
                return RecoveryResult(
                    success=True,
                    action_taken=RecoveryAction.RETRY,
                    message="用户选择重试连接",
                    retry_suggested=True
                )
            elif choice == 1:  # 修改配置
                return RecoveryResult(
                    success=True,
                    action_taken=RecoveryAction.USER_INPUT,
                    message="用户选择修改连接配置",
                    user_input_required=True
                )
            else:  # 退出程序
                return RecoveryResult(
                    success=False,
                    action_taken=RecoveryAction.SHUTDOWN,
                    message="用户选择退出程序"
                )
        
        return RecoveryResult(
            success=True,
            action_taken=RecoveryAction.USER_INPUT,
            message="等待用户输入",
            user_input_required=True
        )
    
    def _handle_default_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理使用默认值的恢复"""
        self.logger.info("使用默认配置进行恢复")
        return RecoveryResult(
            success=True,
            action_taken=RecoveryAction.USE_DEFAULT,
            message="已切换到默认配置"
        )
    
    def _handle_restart_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理重启组件的恢复"""
        component = error_info.context.get('component', '未知组件')
        self.logger.info(f"重启组件: {component}")
        return RecoveryResult(
            success=True,
            action_taken=RecoveryAction.RESTART_COMPONENT,
            message=f"正在重启 {component}"
        )
    
    def _handle_skip_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理跳过错误的恢复"""
        self.logger.info("跳过当前错误，继续执行")
        return RecoveryResult(
            success=True,
            action_taken=RecoveryAction.SKIP,
            message="已跳过当前错误，继续执行"
        )
    
    def _handle_shutdown_recovery(self, error_info: ErrorInfo) -> RecoveryResult:
        """处理关闭程序的恢复"""
        self.logger.critical("严重错误，需要关闭程序")
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.SHUTDOWN,
            message="检测到严重错误，程序将关闭"
        )
    
    def handle_device_error(self, error: Exception, device_info: Optional[str] = None) -> ErrorInfo:
        """
        处理设备相关错误
        
        Args:
            error: 设备错误
            device_info: 设备信息
            
        Returns:
            错误信息
        """
        context = {"device_info": device_info, "component": "audio_manager"} if device_info else {"component": "audio_manager"}
        return self.handle_error(error, ErrorType.DEVICE_ERROR, context)
    
    def handle_connection_error(self, error: Exception, 
                              connection_info: Optional[Dict[str, Any]] = None) -> ErrorInfo:
        """
        处理连接错误
        
        Args:
            error: 连接错误
            connection_info: 连接信息
            
        Returns:
            错误信息
        """
        context = connection_info or {"component": "connection_manager"}
        return self.handle_error(error, ErrorType.CONNECTION_ERROR, context)
    
    def handle_processing_error(self, error: Exception, 
                              processing_stage: Optional[str] = None) -> ErrorInfo:
        """
        处理处理过程错误
        
        Args:
            error: 处理错误
            processing_stage: 处理阶段
            
        Returns:
            错误信息
        """
        context = {"processing_stage": processing_stage, "component": processing_stage} if processing_stage else {"component": "processor"}
        return self.handle_error(error, ErrorType.PROCESSING_ERROR, context)
    
    def handle_config_error(self, error: Exception, 
                           config_type: Optional[str] = None) -> ErrorInfo:
        """
        处理配置错误
        
        Args:
            error: 配置错误
            config_type: 配置类型
            
        Returns:
            错误信息
        """
        context = {"config_type": config_type, "component": "config_manager"} if config_type else {"component": "config_manager"}
        return self.handle_error(error, ErrorType.CONFIG_ERROR, context)
    
    def handle_audio_error(self, error: Exception, 
                          audio_context: Optional[Dict[str, Any]] = None) -> ErrorInfo:
        """
        处理音频错误
        
        Args:
            error: 音频错误
            audio_context: 音频上下文
            
        Returns:
            错误信息
        """
        context = audio_context or {"component": "audio_manager"}
        return self.handle_error(error, ErrorType.AUDIO_ERROR, context)
    
    def set_recovery_strategy(self, error_type: ErrorType, action: RecoveryAction):
        """
        设置恢复策略
        
        Args:
            error_type: 错误类型
            action: 恢复动作
        """
        self._recovery_strategies[error_type] = action
        self.logger.debug(f"设置恢复策略: {error_type} -> {action}")
    
    def get_recovery_action(self, error_type: ErrorType) -> Optional[RecoveryAction]:
        """
        获取恢复动作
        
        Args:
            error_type: 错误类型
            
        Returns:
            恢复动作
        """
        return self._recovery_strategies.get(error_type)
    
    def get_error_history(self, error_type: Optional[ErrorType] = None, 
                         limit: Optional[int] = None) -> List[ErrorInfo]:
        """
        获取错误历史
        
        Args:
            error_type: 过滤的错误类型
            limit: 返回数量限制
            
        Returns:
            错误历史列表
        """
        history = self._error_history
        
        if error_type:
            history = [e for e in history if e.error_type == error_type]
        
        if limit:
            history = history[-limit:]
        
        return history
    
    def clear_error_history(self):
        """清空错误历史"""
        self._error_history.clear()
        self.logger.debug("已清空错误历史")
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Returns:
            错误统计字典
        """
        if not self._error_history:
            return {"total_errors": 0}
        
        stats = {
            "total_errors": len(self._error_history),
            "by_type": {},
            "by_severity": {},
            "recent_errors": len([e for e in self._error_history if time.time() - e.timestamp < 3600])  # 最近1小时
        }
        
        for error in self._error_history:
            # 按类型统计
            error_type = error.error_type.value
            stats["by_type"][error_type] = stats["by_type"].get(error_type, 0) + 1
            
            # 按严重程度统计
            severity = error.severity.value
            stats["by_severity"][severity] = stats["by_severity"].get(severity, 0) + 1
        
        return stats


# 全局错误处理器实例
global_error_handler = ErrorHandler()