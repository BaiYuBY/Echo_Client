"""
错误处理非交互式演示

演示错误处理系统的功能，无需用户输入。
"""

import time
from .error_handler import (
    global_error_handler, ErrorType, RecoveryAction, 
    DeviceError, ConnectionError, ProcessingError, AudioError
)
from .system_recovery import global_system_recovery
from .error_monitoring import global_error_monitor


class MockDisplayManager:
    """模拟显示管理器（非交互式）"""
    
    def show_error(self, message: str):
        """显示错误消息"""
        print(f"[错误] {message}")
    
    def prompt_user_choice(self, message: str, options: list) -> int:
        """自动选择第一个选项"""
        print(f"\n{message}")
        for i, option in enumerate(options):
            print(f"{i + 1}. {option}")
        print(f"自动选择: {options[0]}")
        return 0


def main():
    """主演示函数"""
    print("CLI语音客户端错误处理系统演示（非交互式）")
    print("=" * 60)
    
    display_manager = MockDisplayManager()
    global_error_handler.set_display_manager(display_manager)
    
    # 1. 演示设备错误处理
    print("\n=== 1. 设备错误处理 ===")
    try:
        raise DeviceError("设备初始化失败", "设备ID 999 无效")
    except DeviceError as e:
        error_info = global_error_handler.handle_device_error(e, "麦克风设备")
        recovery_result = global_error_handler.attempt_recovery(error_info)
        print(f"恢复结果: {recovery_result.message}")
    
    # 2. 演示连接错误处理
    print("\n=== 2. 连接错误处理 ===")
    try:
        raise ConnectionError("连接超时", "服务器无响应")
    except ConnectionError as e:
        error_info = global_error_handler.handle_connection_error(e)
        recovery_result = global_error_handler.attempt_recovery(error_info)
        print(f"恢复结果: {recovery_result.message}")
    
    # 3. 演示音频错误处理
    print("\n=== 3. 音频错误处理 ===")
    try:
        raise AudioError("音频播放失败", "设备忙碌")
    except AudioError as e:
        error_info = global_error_handler.handle_audio_error(e)
        recovery_result = global_error_handler.attempt_recovery(error_info)
        print(f"恢复结果: {recovery_result.message}")
    
    # 4. 演示错误监控
    print("\n=== 4. 错误监控 ===")
    
    # 注册警报回调
    def alert_callback(alert):
        print(f"🚨 警报: {alert.pattern.description} (错误数: {alert.error_count})")
    
    global_error_monitor.register_alert_callback(alert_callback)
    
    # 生成多个设备错误来触发警报
    for i in range(4):
        error_info = global_error_handler.handle_device_error(
            DeviceError(f"设备错误 {i + 1}"), f"设备 {i + 1}"
        )
        global_error_monitor.record_error(error_info)
    
    # 5. 显示统计信息
    print("\n=== 5. 统计信息 ===")
    error_stats = global_error_handler.get_error_statistics()
    print(f"总处理错误数: {error_stats['total_errors']}")
    print(f"按类型分布: {dict(error_stats['by_type'])}")
    
    monitor_stats = global_error_monitor.get_error_statistics()
    print(f"监控错误数: {monitor_stats['total_errors']}")
    
    # 6. 演示恢复计划
    print("\n=== 6. 恢复计划 ===")
    error_info = global_error_handler.handle_device_error(
        DeviceError("设备故障"), "测试设备"
    )
    plan = global_system_recovery.create_recovery_plan(error_info)
    print(f"推荐动作: {plan['recommended_action']}")
    print(f"预计时间: {plan['estimated_time']} 秒")
    print(f"成功概率: {plan['success_probability']:.0%}")
    
    print("\n演示完成! ✅")


if __name__ == "__main__":
    main()