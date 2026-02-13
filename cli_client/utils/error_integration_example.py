"""
错误处理集成示例

演示如何在CLI语音客户端中集成和使用错误处理系统。
"""

import time
from typing import Optional
from .error_handler import (
    global_error_handler, ErrorType, RecoveryAction, 
    DeviceError, ConnectionError, ProcessingError, AudioError
)
from .system_recovery import global_system_recovery
from .error_monitoring import global_error_monitor


class MockDisplayManager:
    """模拟显示管理器"""
    
    def show_error(self, message: str):
        """显示错误消息"""
        print(f"[错误] {message}")
    
    def prompt_user_choice(self, message: str, options: list) -> int:
        """提示用户选择"""
        print(f"\n{message}")
        for i, option in enumerate(options):
            print(f"{i + 1}. {option}")
        
        while True:
            try:
                choice = int(input("请选择 (输入数字): ")) - 1
                if 0 <= choice < len(options):
                    return choice
                else:
                    print("无效选择，请重新输入")
            except ValueError:
                print("请输入有效数字")


class MockAudioManager:
    """模拟音频管理器"""
    
    def __init__(self):
        self.is_running = False
        self.restart_count = 0
    
    def initialize_device(self, device_id: int) -> bool:
        """初始化音频设备"""
        if device_id == 999:  # 模拟无效设备
            raise DeviceError("设备不存在", f"设备ID {device_id} 无效")
        
        if device_id == 888:  # 模拟设备忙碌
            raise DeviceError("设备忙碌", "设备正被其他应用程序使用")
        
        print(f"音频设备 {device_id} 初始化成功")
        self.is_running = True
        return True
    
    def restart(self) -> bool:
        """重启音频管理器"""
        print("正在重启音频管理器...")
        self.restart_count += 1
        self.is_running = True
        return True
    
    def play_audio(self, audio_data: bytes) -> bool:
        """播放音频"""
        if not self.is_running:
            raise AudioError("音频管理器未运行", "请先初始化音频设备")
        
        # 模拟播放失败
        if len(audio_data) == 0:
            raise AudioError("音频数据为空", "无法播放空音频")
        
        print(f"播放音频数据 ({len(audio_data)} 字节)")
        return True


class MockConnectionManager:
    """模拟连接管理器"""
    
    def __init__(self):
        self.is_connected = False
        self.connection_attempts = 0
    
    def connect(self, host: str, port: int) -> bool:
        """连接到服务器"""
        self.connection_attempts += 1
        
        if host == "invalid.server":
            raise ConnectionError("无法解析主机名", f"主机 {host} 不存在")
        
        if port == 9999:  # 模拟端口不可达
            raise ConnectionError("连接被拒绝", f"端口 {port} 不可达")
        
        if self.connection_attempts <= 2:  # 前两次连接失败
            raise ConnectionError("连接超时", "服务器无响应")
        
        print(f"成功连接到 {host}:{port}")
        self.is_connected = True
        return True


def demonstrate_device_error_handling():
    """演示设备错误处理"""
    print("\n=== 设备错误处理演示 ===")
    
    audio_manager = MockAudioManager()
    display_manager = MockDisplayManager()
    
    # 设置显示管理器
    global_error_handler.set_display_manager(display_manager)
    
    # 注册音频管理器重启回调
    global_system_recovery.register_component(
        "audio_manager", 
        audio_manager.restart,
        max_restarts=3
    )
    
    try:
        # 尝试初始化无效设备
        audio_manager.initialize_device(999)
    except DeviceError as e:
        print(f"捕获设备错误: {e}")
        
        # 处理错误
        error_info = global_error_handler.handle_device_error(e, "麦克风设备")
        
        # 尝试恢复
        recovery_result = global_error_handler.attempt_recovery(error_info)
        print(f"恢复结果: {recovery_result.message}")
        
        if recovery_result.user_input_required:
            print("需要用户输入来解决问题")


def demonstrate_connection_error_handling():
    """演示连接错误处理"""
    print("\n=== 连接错误处理演示 ===")
    
    connection_manager = MockConnectionManager()
    display_manager = MockDisplayManager()
    
    global_error_handler.set_display_manager(display_manager)
    
    # 尝试连接多次，演示重试机制
    for attempt in range(4):
        try:
            print(f"\n连接尝试 {attempt + 1}")
            connection_manager.connect("localhost", 8080)
            break
        except ConnectionError as e:
            print(f"连接失败: {e}")
            
            # 处理连接错误
            error_info = global_error_handler.handle_connection_error(
                e, {"host": "localhost", "port": 8080, "attempt": attempt + 1}
            )
            
            # 尝试恢复
            recovery_result = global_error_handler.attempt_recovery(error_info)
            print(f"恢复动作: {recovery_result.message}")
            
            if not recovery_result.success and not recovery_result.retry_suggested:
                print("连接恢复失败，停止尝试")
                break
            
            if recovery_result.retry_suggested:
                print("等待重试...")
                time.sleep(1)


def demonstrate_audio_error_handling():
    """演示音频错误处理"""
    print("\n=== 音频错误处理演示 ===")
    
    audio_manager = MockAudioManager()
    
    # 注册音频管理器
    global_system_recovery.register_component(
        "audio_manager", 
        audio_manager.restart
    )
    
    try:
        # 尝试播放空音频
        audio_manager.play_audio(b"")
    except AudioError as e:
        print(f"音频错误: {e}")
        
        # 处理音频错误
        error_info = global_error_handler.handle_audio_error(
            e, {"component": "audio_manager", "operation": "play_audio"}
        )
        
        # 执行系统恢复
        recovery_success = global_system_recovery.perform_system_recovery(error_info)
        print(f"系统恢复{'成功' if recovery_success else '失败'}")
        
        # 重试播放
        try:
            audio_manager.play_audio(b"test audio data")
        except Exception as retry_error:
            print(f"重试失败: {retry_error}")


def demonstrate_error_monitoring():
    """演示错误监控"""
    print("\n=== 错误监控演示 ===")
    
    # 注册警报回调
    def alert_callback(alert):
        print(f"🚨 警报触发: {alert.pattern.description}")
        print(f"   错误数量: {alert.error_count}")
        print(f"   建议动作: {alert.pattern.suggested_action}")
    
    global_error_monitor.register_alert_callback(alert_callback)
    
    # 模拟频繁的设备错误
    print("模拟频繁设备错误...")
    for i in range(4):
        error_info = global_error_handler.handle_device_error(
            DeviceError(f"设备错误 {i + 1}"), f"设备 {i + 1}"
        )
        global_error_monitor.record_error(error_info)
        time.sleep(0.1)
    
    # 显示错误统计
    stats = global_error_monitor.get_error_statistics()
    print(f"\n错误统计:")
    print(f"  总错误数: {stats['total_errors']}")
    print(f"  按类型分布: {dict(stats['by_type'])}")
    
    # 显示活跃警报
    alerts = global_error_monitor.get_active_alerts()
    print(f"  活跃警报数: {len(alerts)}")


def demonstrate_recovery_plan():
    """演示恢复计划"""
    print("\n=== 恢复计划演示 ===")
    
    # 创建不同类型的错误信息
    errors = [
        (DeviceError("设备初始化失败"), ErrorType.DEVICE_ERROR),
        (ConnectionError("网络连接中断"), ErrorType.CONNECTION_ERROR),
        (AudioError("音频播放失败"), ErrorType.AUDIO_ERROR),
        (ProcessingError("VAD检测失败"), ErrorType.PROCESSING_ERROR)
    ]
    
    for error, error_type in errors:
        error_info = global_error_handler.handle_error(error, error_type)
        plan = global_system_recovery.create_recovery_plan(error_info)
        
        print(f"\n{error_type.value} 恢复计划:")
        print(f"  推荐动作: {plan['recommended_action']}")
        print(f"  预计时间: {plan['estimated_time']} 秒")
        print(f"  成功概率: {plan['success_probability']:.0%}")
        print(f"  恢复步骤:")
        for i, step in enumerate(plan['steps'], 1):
            print(f"    {i}. {step}")


def main():
    """主演示函数"""
    print("CLI语音客户端错误处理系统演示")
    print("=" * 50)
    
    # 演示各种错误处理场景
    demonstrate_device_error_handling()
    demonstrate_connection_error_handling()
    demonstrate_audio_error_handling()
    demonstrate_error_monitoring()
    demonstrate_recovery_plan()
    
    print("\n演示完成!")
    
    # 显示最终统计
    print("\n=== 最终统计 ===")
    error_stats = global_error_handler.get_error_statistics()
    print(f"总处理错误数: {error_stats['total_errors']}")
    
    component_stats = global_system_recovery.get_all_components_status()
    print(f"注册组件数: {len(component_stats)}")
    
    monitor_stats = global_error_monitor.get_error_statistics()
    print(f"监控错误数: {monitor_stats['total_errors']}")


if __name__ == "__main__":
    main()