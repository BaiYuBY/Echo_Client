"""
显示管理器使用示例

演示如何使用DisplayManager和InteractionFlow进行完整的用户交互。
"""

import time
from ..config.models import DisplayConfig, AudioConfig, ConnectionConfig
from ..audio.manager import AudioManager, AudioDevice, AudioLevel
from ..connection.manager import ConnectionManager, ConnectionStatus, ServerResponse
from .manager import DisplayManager
from .interaction_flow import InteractionFlow


def create_mock_audio_manager():
    """创建模拟的音频管理器"""
    class MockAudioManager:
        def __init__(self):
            self.level_callback = None
            self.is_recording = False
        
        def list_audio_devices(self):
            return [
                AudioDevice(index=0, name="内置麦克风", max_input_channels=1, 
                           default_sample_rate=16000, is_default=True),
                AudioDevice(index=1, name="USB麦克风", max_input_channels=2, 
                           default_sample_rate=44100, is_default=False)
            ]
        
        def select_device(self, device_index):
            print(f"模拟选择设备: {device_index}")
            return True
        
        def start_recording(self):
            self.is_recording = True
            print("模拟开始录制")
            return True
        
        def stop_recording(self):
            self.is_recording = False
            print("模拟停止录制")
            return b"mock_audio_data"
        
        def set_level_callback(self, callback):
            self.level_callback = callback
        
        def play_audio_async(self, audio_data, sample_rate):
            print(f"模拟播放音频: {len(audio_data)} 字节, {sample_rate}Hz")
    
    return MockAudioManager()


def create_mock_connection_manager():
    """创建模拟的连接管理器"""
    class MockConnectionManager:
        def __init__(self):
            self.status_callback = None
            self.response_callback = None
            self.connected = False
        
        def connect(self):
            print("模拟连接服务器...")
            time.sleep(1)  # 模拟连接延迟
            self.connected = True
            if self.status_callback:
                self.status_callback(ConnectionStatus.CONNECTED)
            return True
        
        def disconnect(self):
            self.connected = False
            if self.status_callback:
                self.status_callback(ConnectionStatus.DISCONNECTED)
        
        def is_connected(self):
            return self.connected
        
        def send_text(self, text):
            print(f"模拟发送文本: {text}")
            # 模拟服务器响应
            if self.response_callback:
                response = ServerResponse(
                    text=f"收到您的消息: {text}",
                    has_audio=True,
                    audio_data=b"mock_response_audio",
                    sample_rate=16000
                )
                self.response_callback(response)
            return True
        
        def receive_response(self):
            return None  # 响应通过回调处理
        
        def set_status_callback(self, callback):
            self.status_callback = callback
        
        def set_response_callback(self, callback):
            self.response_callback = callback
    
    return MockConnectionManager()


def demo_display_manager():
    """演示DisplayManager的基本功能"""
    print("=== DisplayManager 功能演示 ===\n")
    
    # 创建配置
    config = DisplayConfig(
        show_audio_level=True,
        update_interval=0.1,
        color_enabled=True
    )
    
    # 创建显示管理器
    display = DisplayManager(config)
    
    try:
        # 1. 显示启动屏幕
        display.show_startup_screen()
        time.sleep(2)
        
        # 2. 模拟设备选择
        devices = [
            AudioDevice(index=0, name="内置麦克风", max_input_channels=1, 
                       default_sample_rate=16000, is_default=True),
            AudioDevice(index=1, name="USB麦克风", max_input_channels=2, 
                       default_sample_rate=44100, is_default=False)
        ]
        
        print("\n模拟设备选择（自动选择第一个设备）...")
        # 在实际使用中，这里会等待用户输入
        selected_index = 0
        display.context.selected_device = devices[selected_index]
        print(f"已选择: {devices[selected_index].name}")
        
        # 3. 显示连接状态
        display.show_connection_status(ConnectionStatus.CONNECTING, "正在连接服务器...")
        time.sleep(1)
        display.show_connection_status(ConnectionStatus.CONNECTED, "连接成功")
        
        # 4. 显示监听状态
        display.show_listening_status()
        
        # 5. 模拟音频级别更新
        print("\n模拟音频级别变化...")
        for i in range(5):
            level = AudioLevel(
                current_level=0.1 + i * 0.2,
                peak_level=0.3 + i * 0.15,
                is_speaking=i > 2,
                timestamp=time.time()
            )
            display.show_audio_level(level)
            time.sleep(0.5)
        
        print("\n")  # 换行
        
        # 6. 显示识别结果
        display.show_recognition_result("你好，这是测试语音识别")
        
        # 7. 显示服务器响应
        display.show_server_response("您好！我收到了您的消息。", has_audio=True)
        
        # 8. 显示错误
        display.show_error("这是一个测试错误", "测试错误类型")
        
        print("\nDisplayManager 演示完成")
    
    finally:
        display.cleanup()


def demo_interaction_flow():
    """演示InteractionFlow的完整流程"""
    print("\n=== InteractionFlow 完整流程演示 ===\n")
    
    # 创建配置
    display_config = DisplayConfig(color_enabled=True)
    audio_config = AudioConfig()
    connection_config = ConnectionConfig()
    
    # 创建管理器
    display_manager = DisplayManager(display_config)
    audio_manager = create_mock_audio_manager()
    connection_manager = create_mock_connection_manager()
    
    # 创建交互流程
    interaction = InteractionFlow(display_manager, audio_manager, connection_manager)
    
    try:
        print("启动交互流程演示...")
        
        # 模拟启动流程
        print("\n1. 启动流程")
        interaction._handle_startup()
        
        # 模拟设备选择（自动选择）
        print("\n2. 设备选择流程")
        devices = audio_manager.list_audio_devices()
        display_manager.show_device_selection(devices)
        print("自动选择第一个设备...")
        interaction.selected_device = devices[0]
        
        # 模拟连接设置
        print("\n3. 连接设置流程")
        if connection_manager.connect():
            print("连接成功")
        
        # 模拟发送文本
        print("\n4. 发送文本到服务器")
        interaction.send_text_to_server("这是测试消息")
        
        # 模拟音频级别回调
        print("\n5. 音频级别回调演示")
        level = AudioLevel(
            current_level=0.6,
            peak_level=0.8,
            is_speaking=True,
            timestamp=time.time()
        )
        interaction._on_audio_level_update(level)
        
        # 模拟服务器响应
        print("\n6. 服务器响应处理")
        response = ServerResponse(
            text="这是服务器的回复",
            has_audio=True,
            audio_data=b"mock_audio_response",
            sample_rate=16000
        )
        interaction._process_server_response(response)
        
        print("\nInteractionFlow 演示完成")
    
    finally:
        interaction.stop_interaction_flow()
        display_manager.cleanup()


def demo_user_choice():
    """演示用户选择功能"""
    print("\n=== 用户选择功能演示 ===\n")
    
    config = DisplayConfig(color_enabled=True)
    display = DisplayManager(config)
    
    try:
        # 模拟用户选择（在实际使用中会等待用户输入）
        options = ["选项1: 重试连接", "选项2: 修改配置", "选项3: 退出程序"]
        
        print("模拟用户选择界面...")
        print("请选择操作:")
        for i, option in enumerate(options):
            print(f"{i + 1}. {option}")
        
        print("模拟用户选择第1个选项")
        choice = 0  # 在实际使用中，这会是用户的输入
        
        print(f"用户选择了: {options[choice]}")
    
    finally:
        display.cleanup()


if __name__ == "__main__":
    """运行所有演示"""
    try:
        # 演示DisplayManager基本功能
        demo_display_manager()
        
        # 演示InteractionFlow完整流程
        demo_interaction_flow()
        
        # 演示用户选择功能
        demo_user_choice()
        
        print("\n所有演示完成！")
    
    except KeyboardInterrupt:
        print("\n用户中断演示")
    except Exception as e:
        print(f"\n演示过程中发生错误: {e}")