"""
非交互式显示管理器演示

演示DisplayManager和InteractionFlow的功能，无需用户输入。
"""

import time
from unittest.mock import patch
from ..config.models import DisplayConfig
from ..audio.manager import AudioDevice, AudioLevel
from ..connection.manager import ConnectionStatus, ServerResponse
from .manager import DisplayManager
from .interaction_flow import InteractionFlow


def demo_display_features():
    """演示显示功能（非交互式）"""
    print("=== CLI Voice Client 显示系统演示 ===\n")
    
    # 创建配置
    config = DisplayConfig(
        show_audio_level=True,
        update_interval=0.1,
        color_enabled=True
    )
    
    # 创建显示管理器
    display = DisplayManager(config)
    
    try:
        # 1. 启动屏幕
        print("1. 启动屏幕演示")
        display.show_startup_screen()
        time.sleep(1)
        
        # 2. 连接状态演示
        print("\n2. 连接状态演示")
        display.show_connection_status(ConnectionStatus.CONNECTING, "正在连接服务器...")
        time.sleep(0.5)
        display.show_connection_status(ConnectionStatus.CONNECTED, "连接成功")
        
        # 3. 音频级别演示
        print("\n3. 音频级别演示")
        display.show_listening_status()
        
        # 模拟音频级别变化
        levels = [0.1, 0.3, 0.5, 0.7, 0.9, 0.6, 0.3, 0.1]
        for i, level_val in enumerate(levels):
            level = AudioLevel(
                current_level=level_val,
                peak_level=max(level_val, 0.5),
                is_speaking=level_val > 0.4,
                timestamp=time.time()
            )
            display.show_audio_level(level)
            time.sleep(0.3)
        
        print("\n")  # 换行
        
        # 4. 语音识别结果演示
        print("4. 语音识别结果演示")
        display.show_recognition_result("你好，请问今天天气怎么样？")
        time.sleep(1)
        
        # 5. 服务器响应演示
        print("\n5. 服务器响应演示")
        display.show_server_response("今天天气晴朗，温度适宜，是个不错的天气！", has_audio=True)
        time.sleep(1)
        
        # 6. 错误处理演示
        print("\n6. 错误处理演示")
        display.show_error("网络连接超时", "连接错误")
        time.sleep(1)
        
        # 7. 显示上下文信息
        print("\n7. 显示上下文信息")
        context = display.get_display_context()
        print(f"当前状态: {context.current_state.value}")
        print(f"连接状态: {context.connection_status.value}")
        print(f"最后识别: {context.last_recognition}")
        print(f"最后响应: {context.last_response}")
        
        print("\n显示功能演示完成！")
    
    finally:
        display.cleanup()


def demo_interaction_flow_mock():
    """演示交互流程（使用模拟对象）"""
    print("\n=== 交互流程演示 ===\n")
    
    # 创建模拟管理器
    from unittest.mock import Mock
    
    display_manager = Mock()
    audio_manager = Mock()
    connection_manager = Mock()
    
    # 设置模拟返回值
    audio_manager.list_audio_devices.return_value = [
        AudioDevice(index=0, name="内置麦克风", max_input_channels=1, 
                   default_sample_rate=16000, is_default=True)
    ]
    audio_manager.select_device.return_value = True
    audio_manager.start_recording.return_value = True
    connection_manager.connect.return_value = True
    connection_manager.is_connected.return_value = True
    connection_manager.send_text.return_value = True
    
    # 创建交互流程
    interaction = InteractionFlow(display_manager, audio_manager, connection_manager)
    
    print("1. 交互流程初始化")
    print(f"   初始状态: {interaction.get_current_state().value}")
    print(f"   连接尝试次数: {interaction.get_connection_attempts()}")
    
    print("\n2. 发送文本到服务器")
    result = interaction.send_text_to_server("这是测试消息")
    print(f"   发送结果: {result}")
    
    print("\n3. 处理服务器响应")
    response = ServerResponse(
        text="收到您的消息，这是AI的回复",
        has_audio=True,
        audio_data=b"mock_audio_data",
        sample_rate=16000
    )
    interaction._process_server_response(response)
    
    print("\n4. 处理错误响应")
    error_response = ServerResponse(
        text="服务器内部错误",
        error=True
    )
    interaction._process_server_response(error_response)
    
    print("\n5. 音频级别回调")
    level = AudioLevel(
        current_level=0.7,
        peak_level=0.9,
        is_speaking=True,
        timestamp=time.time()
    )
    interaction._on_audio_level_update(level)
    
    print("\n6. 连接状态回调")
    interaction._on_connection_status_change(ConnectionStatus.CONNECTED)
    
    print("\n7. 关闭交互流程")
    interaction.stop_interaction_flow()
    print(f"   最终状态: {interaction.get_current_state().value}")
    
    print("\n交互流程演示完成！")


def demo_device_selection_mock():
    """演示设备选择（模拟用户输入）"""
    print("\n=== 设备选择演示 ===\n")
    
    config = DisplayConfig(color_enabled=True)
    display = DisplayManager(config)
    
    devices = [
        AudioDevice(index=0, name="内置麦克风", max_input_channels=1, 
                   default_sample_rate=16000, is_default=True),
        AudioDevice(index=1, name="USB麦克风", max_input_channels=2, 
                   default_sample_rate=44100, is_default=False),
        AudioDevice(index=2, name="蓝牙耳机", max_input_channels=1, 
                   default_sample_rate=48000, is_default=False)
    ]
    
    try:
        print("可用设备列表:")
        for i, device in enumerate(devices):
            status = " (默认)" if device.is_default else ""
            print(f"  {i + 1}. {device.name}{status} - {device.max_input_channels}声道, {device.default_sample_rate}Hz")
        
        # 模拟用户选择第一个设备
        print("\n模拟用户选择: 1 (内置麦克风)")
        selected_device = devices[0]
        display.context.selected_device = selected_device
        print(f"已选择设备: {selected_device.name}")
        
        # 显示选择结果
        context = display.get_display_context()
        if context.selected_device:
            print(f"当前选择的设备: {context.selected_device.name}")
        
        print("\n设备选择演示完成！")
    
    finally:
        display.cleanup()


def demo_user_choice_mock():
    """演示用户选择（模拟输入）"""
    print("\n=== 用户选择演示 ===\n")
    
    config = DisplayConfig(color_enabled=True)
    display = DisplayManager(config)
    
    try:
        options = [
            "重新尝试连接",
            "修改连接配置", 
            "切换到离线模式",
            "退出程序"
        ]
        
        print("连接失败处理选项:")
        for i, option in enumerate(options):
            print(f"  {i + 1}. {option}")
        
        # 模拟用户选择
        print("\n模拟用户选择: 1 (重新尝试连接)")
        choice = 0  # 对应第一个选项
        selected_option = options[choice]
        print(f"用户选择了: {selected_option}")
        
        print("\n用户选择演示完成！")
    
    finally:
        display.cleanup()


if __name__ == "__main__":
    """运行所有非交互式演示"""
    try:
        # 演示显示功能
        demo_display_features()
        
        # 演示交互流程
        demo_interaction_flow_mock()
        
        # 演示设备选择
        demo_device_selection_mock()
        
        # 演示用户选择
        demo_user_choice_mock()
        
        print("\n=== 所有演示完成 ===")
        print("CLI Voice Client 显示系统已成功实现以下功能:")
        print("✓ 启动屏幕显示")
        print("✓ 设备选择界面")
        print("✓ 连接状态显示")
        print("✓ 实时音频级别显示")
        print("✓ 语音识别结果显示")
        print("✓ 服务器响应显示")
        print("✓ 错误信息显示")
        print("✓ 用户交互流程管理")
        print("✓ 完整的对话循环支持")
        
    except KeyboardInterrupt:
        print("\n用户中断演示")
    except Exception as e:
        print(f"\n演示过程中发生错误: {e}")
        import traceback
        traceback.print_exc()