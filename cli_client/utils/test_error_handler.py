"""
错误处理器测试

测试错误处理和恢复功能。
"""

import pytest
import time
from unittest.mock import Mock, patch
from .error_handler import (
    ErrorHandler, ErrorType, RecoveryAction, ErrorSeverity,
    ErrorInfo, RecoveryResult, DeviceError, ConnectionError,
    ProcessingError, ConfigError, AudioError
)
from .system_recovery import SystemRecovery
from .error_monitoring import ErrorMonitor


class TestErrorHandler:
    """错误处理器测试类"""
    
    def setup_method(self):
        """测试前设置"""
        self.error_handler = ErrorHandler()
        self.mock_display_manager = Mock()
        self.error_handler.set_display_manager(self.mock_display_manager)
    
    def test_handle_device_error(self):
        """测试设备错误处理"""
        device_error = DeviceError("设备初始化失败", "设备不可用")
        error_info = self.error_handler.handle_device_error(device_error, "麦克风")
        
        assert error_info.error_type == ErrorType.DEVICE_ERROR
        assert error_info.message == "设备初始化失败"
        assert error_info.details == "设备不可用"
        assert error_info.context["device_info"] == "麦克风"
        assert error_info.recovery_action == RecoveryAction.USER_INPUT
        assert error_info.user_message is not None
    
    def test_handle_connection_error(self):
        """测试连接错误处理"""
        conn_error = ConnectionError("连接超时", "服务器无响应")
        error_info = self.error_handler.handle_connection_error(
            conn_error, {"host": "localhost", "port": 8080}
        )
        
        assert error_info.error_type == ErrorType.CONNECTION_ERROR
        assert error_info.recovery_action == RecoveryAction.RETRY
        assert error_info.context["host"] == "localhost"
    
    def test_handle_processing_error(self):
        """测试处理错误"""
        proc_error = ProcessingError("VAD检测失败")
        error_info = self.error_handler.handle_processing_error(proc_error, "VAD")
        
        assert error_info.error_type == ErrorType.PROCESSING_ERROR
        assert error_info.recovery_action == RecoveryAction.SKIP
        assert error_info.context["processing_stage"] == "VAD"
    
    def test_handle_config_error(self):
        """测试配置错误处理"""
        config_error = ConfigError("配置文件格式错误")
        error_info = self.error_handler.handle_config_error(config_error, "audio")
        
        assert error_info.error_type == ErrorType.CONFIG_ERROR
        assert error_info.recovery_action == RecoveryAction.USE_DEFAULT
        assert error_info.context["config_type"] == "audio"
    
    def test_handle_audio_error(self):
        """测试音频错误处理"""
        audio_error = AudioError("音频播放失败")
        error_info = self.error_handler.handle_audio_error(
            audio_error, {"sample_rate": 44100}
        )
        
        assert error_info.error_type == ErrorType.AUDIO_ERROR
        assert error_info.recovery_action == RecoveryAction.RESTART_COMPONENT
        assert error_info.context["sample_rate"] == 44100
    
    def test_error_severity_determination(self):
        """测试错误严重程度判断"""
        # 系统错误应该是严重级别
        system_error = Exception("系统崩溃")
        error_info = self.error_handler.handle_error(system_error, ErrorType.SYSTEM_ERROR)
        assert error_info.severity == ErrorSeverity.CRITICAL
        
        # 设备错误应该是高级别
        device_error = DeviceError("设备错误")
        error_info = self.error_handler.handle_device_error(device_error)
        assert error_info.severity == ErrorSeverity.HIGH
    
    def test_retry_recovery(self):
        """测试重试恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.CONNECTION_ERROR,
            message="连接失败",
            recovery_action=RecoveryAction.RETRY,
            max_retries=3
        )
        
        # 第一次重试应该成功
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.action_taken == RecoveryAction.RETRY
        assert error_info.retry_count == 1
        
        # 超过最大重试次数后应该失败
        error_info.retry_count = 3
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is False
        assert result.user_input_required is True
    
    def test_user_input_recovery_device_error(self):
        """测试设备错误的用户输入恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.DEVICE_ERROR,
            message="设备错误",
            recovery_action=RecoveryAction.USER_INPUT
        )
        
        # 模拟用户选择重新选择设备
        self.mock_display_manager.prompt_user_choice.return_value = 0
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.user_input_required is True
        assert "重新选择设备" in result.message
    
    def test_user_input_recovery_connection_error(self):
        """测试连接错误的用户输入恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.CONNECTION_ERROR,
            message="连接错误",
            recovery_action=RecoveryAction.USER_INPUT
        )
        
        # 模拟用户选择重试连接
        self.mock_display_manager.prompt_user_choice.return_value = 0
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.retry_suggested is True
    
    def test_default_recovery(self):
        """测试默认值恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.CONFIG_ERROR,
            message="配置错误",
            recovery_action=RecoveryAction.USE_DEFAULT
        )
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.action_taken == RecoveryAction.USE_DEFAULT
        assert "默认配置" in result.message
    
    def test_restart_recovery(self):
        """测试重启组件恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.AUDIO_ERROR,
            message="音频错误",
            recovery_action=RecoveryAction.RESTART_COMPONENT,
            context={"component": "audio_manager"}
        )
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.action_taken == RecoveryAction.RESTART_COMPONENT
        assert "audio_manager" in result.message
    
    def test_skip_recovery(self):
        """测试跳过恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.PROCESSING_ERROR,
            message="处理错误",
            recovery_action=RecoveryAction.SKIP
        )
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is True
        assert result.action_taken == RecoveryAction.SKIP
    
    def test_shutdown_recovery(self):
        """测试关闭恢复"""
        error_info = ErrorInfo(
            error_type=ErrorType.SYSTEM_ERROR,
            message="系统错误",
            recovery_action=RecoveryAction.SHUTDOWN
        )
        
        result = self.error_handler.attempt_recovery(error_info)
        assert result.success is False
        assert result.action_taken == RecoveryAction.SHUTDOWN
    
    def test_error_callback_registration(self):
        """测试错误回调注册"""
        callback_called = False
        
        def test_callback(error_info):
            nonlocal callback_called
            callback_called = True
        
        self.error_handler.register_callback(ErrorType.DEVICE_ERROR, test_callback)
        
        device_error = DeviceError("测试错误")
        self.error_handler.handle_device_error(device_error)
        
        assert callback_called is True
    
    def test_error_history(self):
        """测试错误历史记录"""
        # 生成一些错误
        for i in range(5):
            error = DeviceError(f"错误 {i}")
            self.error_handler.handle_device_error(error)
        
        history = self.error_handler.get_error_history()
        assert len(history) == 5
        
        # 测试按类型过滤
        device_history = self.error_handler.get_error_history(ErrorType.DEVICE_ERROR)
        assert len(device_history) == 5
        
        # 测试限制数量
        limited_history = self.error_handler.get_error_history(limit=3)
        assert len(limited_history) == 3
    
    def test_error_statistics(self):
        """测试错误统计"""
        # 生成不同类型的错误
        self.error_handler.handle_device_error(DeviceError("设备错误1"))
        self.error_handler.handle_device_error(DeviceError("设备错误2"))
        self.error_handler.handle_connection_error(ConnectionError("连接错误"))
        
        stats = self.error_handler.get_error_statistics()
        assert stats["total_errors"] == 3
        assert stats["by_type"]["device_error"] == 2
        assert stats["by_type"]["connection_error"] == 1
    
    def test_recovery_strategy_customization(self):
        """测试恢复策略自定义"""
        # 修改设备错误的恢复策略
        self.error_handler.set_recovery_strategy(
            ErrorType.DEVICE_ERROR, RecoveryAction.RESTART_COMPONENT
        )
        
        device_error = DeviceError("设备错误")
        error_info = self.error_handler.handle_device_error(device_error)
        
        assert error_info.recovery_action == RecoveryAction.RESTART_COMPONENT
    
    def test_user_friendly_messages(self):
        """测试用户友好消息"""
        device_error = DeviceError("设备初始化失败")
        error_info = self.error_handler.handle_device_error(device_error)
        
        assert error_info.user_message is not None
        assert "音频设备" in error_info.user_message
        assert "请检查设备连接" in error_info.user_message


class TestSystemRecovery:
    """系统恢复测试类"""
    
    def setup_method(self):
        """测试前设置"""
        self.system_recovery = SystemRecovery()
    
    def test_component_registration(self):
        """测试组件注册"""
        restart_callback = Mock(return_value=True)
        
        self.system_recovery.register_component(
            "test_component", restart_callback, max_restarts=2
        )
        
        status = self.system_recovery.get_component_status("test_component")
        assert status is not None
        assert status.name == "test_component"
        assert status.is_running is True
        assert status.max_restarts == 2
    
    def test_component_restart(self):
        """测试组件重启"""
        restart_callback = Mock(return_value=True)
        
        self.system_recovery.register_component("test_component", restart_callback)
        
        # 第一次重启应该成功
        success = self.system_recovery.restart_component("test_component")
        assert success is True
        restart_callback.assert_called_once()
        
        status = self.system_recovery.get_component_status("test_component")
        assert status.restart_count == 1
    
    def test_restart_frequency_limit(self):
        """测试重启频率限制"""
        restart_callback = Mock(return_value=True)
        
        self.system_recovery.register_component(
            "test_component", restart_callback, max_restarts=2, restart_window=60.0
        )
        
        # 连续重启直到达到限制
        for i in range(2):
            success = self.system_recovery.restart_component("test_component")
            assert success is True
        
        # 第三次重启应该失败
        success = self.system_recovery.restart_component("test_component")
        assert success is False
    
    def test_component_health_check(self):
        """测试组件健康检查"""
        restart_callback = Mock(return_value=True)
        
        self.system_recovery.register_component("test_component", restart_callback)
        
        # 初始状态应该健康
        assert self.system_recovery.is_component_healthy("test_component") is True
        
        # 重启多次后应该不健康
        for i in range(3):
            self.system_recovery.restart_component("test_component")
        
        assert self.system_recovery.is_component_healthy("test_component") is False
    
    def test_graceful_shutdown(self):
        """测试优雅关闭"""
        shutdown_callback = Mock()
        self.system_recovery.register_shutdown_callback(shutdown_callback)
        
        success = self.system_recovery.graceful_shutdown()
        assert success is True
        shutdown_callback.assert_called_once()
    
    def test_recovery_plan_creation(self):
        """测试恢复计划创建"""
        error_info = ErrorInfo(
            error_type=ErrorType.DEVICE_ERROR,
            message="设备错误",
            recovery_action=RecoveryAction.USER_INPUT
        )
        
        plan = self.system_recovery.create_recovery_plan(error_info)
        assert plan["error_type"] == "device_error"
        assert plan["recommended_action"] == "user_input"
        assert len(plan["steps"]) > 0
        assert plan["estimated_time"] > 0
        assert 0 <= plan["success_probability"] <= 1


class TestErrorMonitor:
    """错误监控测试类"""
    
    def setup_method(self):
        """测试前设置"""
        self.error_monitor = ErrorMonitor()
    
    def test_error_recording(self):
        """测试错误记录"""
        error_info = ErrorInfo(
            error_type=ErrorType.DEVICE_ERROR,
            message="设备错误",
            severity=ErrorSeverity.HIGH
        )
        
        self.error_monitor.record_error(error_info)
        
        stats = self.error_monitor.get_error_statistics()
        assert stats["total_errors"] == 1
        assert stats["by_type"]["device_error"] == 1
    
    def test_error_pattern_detection(self):
        """测试错误模式检测"""
        alert_triggered = False
        
        def alert_callback(alert):
            nonlocal alert_triggered
            alert_triggered = True
        
        self.error_monitor.register_alert_callback(alert_callback)
        
        # 生成足够的设备错误来触发警报
        for i in range(4):
            error_info = ErrorInfo(
                error_type=ErrorType.DEVICE_ERROR,
                message=f"设备错误 {i}",
                severity=ErrorSeverity.HIGH
            )
            self.error_monitor.record_error(error_info)
        
        assert alert_triggered is True
        
        alerts = self.error_monitor.get_active_alerts()
        assert len(alerts) > 0
    
    def test_error_statistics_with_time_window(self):
        """测试带时间窗口的错误统计"""
        current_time = time.time()
        
        # 记录一些错误
        for i in range(3):
            error_info = ErrorInfo(
                error_type=ErrorType.CONNECTION_ERROR,
                message=f"连接错误 {i}",
                timestamp=current_time - i * 100  # 不同时间的错误
            )
            self.error_monitor.record_error(error_info)
        
        # 获取最近150秒的统计（应该包含前两个错误）
        stats = self.error_monitor.get_error_statistics(time_window=150.0)
        assert stats["total_errors"] == 2  # 只有最近150秒内的错误
    
    def test_error_trends(self):
        """测试错误趋势"""
        current_time = time.time()
        
        # 在不同时间段记录错误
        for i in range(5):
            error_info = ErrorInfo(
                error_type=ErrorType.PROCESSING_ERROR,
                message=f"处理错误 {i}",
                timestamp=current_time - i * 60  # 每分钟一个错误
            )
            self.error_monitor.record_error(error_info)
        
        trends = self.error_monitor.get_error_trends(time_window=600.0, bucket_size=60.0)
        assert "processing_error" in trends
        assert len(trends["processing_error"]) == 10  # 10个时间桶
    
    def test_alert_dismissal(self):
        """测试警报解除"""
        # 触发警报
        for i in range(4):
            error_info = ErrorInfo(
                error_type=ErrorType.DEVICE_ERROR,
                message=f"设备错误 {i}"
            )
            self.error_monitor.record_error(error_info)
        
        alerts = self.error_monitor.get_active_alerts()
        assert len(alerts) > 0
        
        # 解除警报
        alert_id = alerts[0].alert_id
        success = self.error_monitor.dismiss_alert(alert_id)
        assert success is True
        
        alerts = self.error_monitor.get_active_alerts()
        assert len(alerts) == 0
    
    @patch('builtins.open', create=True)
    def test_error_report_export(self, mock_open):
        """测试错误报告导出"""
        mock_file = Mock()
        mock_open.return_value.__enter__.return_value = mock_file
        
        # 记录一些错误
        error_info = ErrorInfo(
            error_type=ErrorType.AUDIO_ERROR,
            message="音频错误"
        )
        self.error_monitor.record_error(error_info)
        
        # 导出报告
        self.error_monitor.export_error_report("test_report.json")
        
        mock_open.assert_called_once()
        mock_file.write.assert_called()


if __name__ == "__main__":
    pytest.main([__file__])