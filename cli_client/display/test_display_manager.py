"""
显示管理器测试

测试DisplayManager的基本功能和用户交互。
"""

import unittest
import time
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

from .manager import DisplayManager, DisplayState, DisplayContext
from .interaction_flow import InteractionFlow, InteractionState
from ..config.models import DisplayConfig
from ..audio.manager import AudioDevice, AudioLevel
from ..connection.manager import ConnectionStatus, ServerResponse


class TestDisplayManager(unittest.TestCase):
    """显示管理器测试类"""
    
    def setUp(self):
        """测试设置"""
        self.config = DisplayConfig(
            show_audio_level=True,
            update_interval=0.1,
            log_level="INFO",
            color_enabled=False  # 测试时禁用颜色
        )
        self.display = DisplayManager(self.config)
    
    def tearDown(self):
        """测试清理"""
        self.display.cleanup()
    
    def test_initialization(self):
        """测试初始化"""
        self.assertEqual(self.display.config.show_audio_level, True)
        self.assertEqual(self.display.config.update_interval, 0.1)
        self.assertEqual(self.display.context.current_state, DisplayState.STARTUP)
        self.assertFalse(self.display.colors_enabled)  # 测试时应该禁用颜色
    
    def test_color_text_disabled(self):
        """测试颜色禁用时的文本处理"""
        text = "测试文本"
        colored_text = self.display._color_text(text, "red", "bold")
        self.assertEqual(colored_text, text)  # 颜色禁用时应该返回原文本
    
    @patch('sys.stdout', new_callable=StringIO)
    def test_show_startup_screen(self, mock_stdout):
        """测试显示启动屏幕"""
        self.display.show_startup_screen()
        
        # 检查状态更新
        self.assertEqual(self.display.context.current_state, DisplayState.STARTUP)
        
        # 检查输出内容
        output = mock_stdout.getvalue()
        self.assertIn("CLI Voice Client", output)
        self.assertIn("语音交互客户端", output)
    
    def test_device_selection_empty_list(self):
        """测试空设备列表的处理"""
        devices = []
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = self.display.show_device_selection(devices)
        
        self.assertEqual(result, -1)  # 应该返回-1表示失败
        output = mock_stdout.getvalue()
        self.assertIn("未检测到可用的音频输入设备", output)
    
    @patch('builtins.input', return_value='1')
    @patch('sys.stdout', new_callable=StringIO)
    def test_device_selection_valid_choice(self, mock_stdout, mock_input):
        """测试有效的设备选择"""
        devices = [
            AudioDevice(index=0, name="测试麦克风", max_input_channels=1, 
                       default_sample_rate=16000, is_default=True)
        ]
        
        result = self.display.show_device_selection(devices)
        
        self.assertEqual(result, 0)  # 应该返回选择的设备索引
        self.assertEqual(self.display.context.selected_device, devices[0])
    
    @patch('builtins.input', return_value='0')
    @patch('sys.stdout', new_callable=StringIO)
    def test_device_selection_cancel(self, mock_stdout, mock_input):
        """测试取消设备选择"""
        devices = [
            AudioDevice(index=0, name="测试麦克风", max_input_channels=1, 
                       default_sample_rate=16000, is_default=False)
        ]
        
        result = self.display.show_device_selection(devices)
        
        self.assertEqual(result, -1)  # 应该返回-1表示取消
    
    def test_connection_status_display(self):
        """测试连接状态显示"""
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            self.display.show_connection_status(ConnectionStatus.CONNECTING, "正在连接...")
        
        # 检查状态更新
        self.assertEqual(self.display.context.connection_status, ConnectionStatus.CONNECTING)
        
        # 检查输出
        output = mock_stdout.getvalue()
        self.assertIn("连接状态", output)
        self.assertIn("连接中", output)
    
    def test_audio_level_display(self):
        """测试音频级别显示"""
        level = AudioLevel(
            current_level=0.5,
            peak_level=0.7,
            is_speaking=True,
            timestamp=time.time()
        )
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            self.display.show_audio_level(level)
        
        # 检查状态更新
        self.assertEqual(self.display.context.audio_level, level)
        
        # 检查输出（应该包含音量条）
        output = mock_stdout.getvalue()
        self.assertIn("🎤", output)
    
    def test_audio_level_disabled(self):
        """测试音频级别显示禁用"""
        # 创建禁用音频级别显示的配置
        config = DisplayConfig(show_audio_level=False)
        display = DisplayManager(config)
        
        level = AudioLevel(
            current_level=0.5,
            peak_level=0.7,
            is_speaking=True,
            timestamp=time.time()
        )
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            display.show_audio_level(level)
        
        # 应该没有输出
        output = mock_stdout.getvalue()
        self.assertEqual(output, "")
        
        display.cleanup()
    
    @patch('sys.stdout', new_callable=StringIO)
    def test_recognition_result_display(self, mock_stdout):
        """测试识别结果显示"""
        text = "这是测试识别结果"
        
        self.display.show_recognition_result(text)
        
        # 检查状态更新
        self.assertEqual(self.display.context.current_state, DisplayState.RECOGNIZING)
        self.assertEqual(self.display.context.last_recognition, text)
        
        # 检查输出
        output = mock_stdout.getvalue()
        self.assertIn("识别结果", output)
        self.assertIn(text, output)
    
    @patch('sys.stdout', new_callable=StringIO)
    def test_server_response_display(self, mock_stdout):
        """测试服务器响应显示"""
        response_text = "这是AI的回复"
        
        self.display.show_server_response(response_text, has_audio=True)
        
        # 检查状态更新
        self.assertEqual(self.display.context.current_state, DisplayState.PLAYING_AUDIO)
        self.assertEqual(self.display.context.last_response, response_text)
        
        # 检查输出
        output = mock_stdout.getvalue()
        self.assertIn("AI回复", output)
        self.assertIn(response_text, output)
        self.assertIn("🔊", output)  # 应该显示音频播放图标
    
    @patch('sys.stdout', new_callable=StringIO)
    def test_error_display(self, mock_stdout):
        """测试错误显示"""
        error_message = "这是测试错误"
        error_type = "测试错误类型"
        
        self.display.show_error(error_message, error_type)
        
        # 检查状态更新
        self.assertEqual(self.display.context.current_state, DisplayState.ERROR)
        self.assertEqual(self.display.context.error_message, error_message)
        
        # 检查输出
        output = mock_stdout.getvalue()
        self.assertIn("错误", output)
        self.assertIn(error_message, output)
        self.assertIn(error_type, output)
    
    @patch('builtins.input', return_value='2')
    @patch('sys.stdout', new_callable=StringIO)
    def test_user_choice_prompt(self, mock_stdout, mock_input):
        """测试用户选择提示"""
        message = "请选择操作"
        options = ["选项1", "选项2", "选项3"]
        
        result = self.display.prompt_user_choice(message, options)
        
        self.assertEqual(result, 1)  # 选择了第2个选项（索引1）
        
        # 检查输出
        output = mock_stdout.getvalue()
        self.assertIn(message, output)
        for option in options:
            self.assertIn(option, output)
    
    def test_display_context(self):
        """测试显示上下文获取"""
        # 设置一些状态
        device = AudioDevice(index=0, name="测试设备", max_input_channels=1, 
                           default_sample_rate=16000, is_default=True)
        level = AudioLevel(current_level=0.3, peak_level=0.5, is_speaking=False, timestamp=time.time())
        
        with self.display.display_lock:
            self.display.context.selected_device = device
            self.display.context.audio_level = level
            self.display.context.last_recognition = "测试识别"
            self.display.context.last_response = "测试响应"
        
        # 获取上下文
        context = self.display.get_display_context()
        
        self.assertEqual(context.selected_device, device)
        self.assertEqual(context.audio_level, level)
        self.assertEqual(context.last_recognition, "测试识别")
        self.assertEqual(context.last_response, "测试响应")
    
    def test_config_update(self):
        """测试配置更新"""
        new_config = DisplayConfig(
            show_audio_level=False,
            update_interval=0.2,
            color_enabled=True
        )
        
        self.display.update_config(new_config)
        
        self.assertEqual(self.display.config.show_audio_level, False)
        self.assertEqual(self.display.config.update_interval, 0.2)
    
    def test_real_time_display_control(self):
        """测试实时显示控制"""
        # 启动实时显示
        self.display.start_real_time_display()
        self.assertTrue(self.display.update_thread.is_alive())
        
        # 停止实时显示
        self.display.stop_real_time_display()
        time.sleep(0.1)  # 等待线程结束
        self.assertFalse(self.display.update_thread.is_alive())


class TestInteractionFlow(unittest.TestCase):
    """交互流程测试类"""
    
    def setUp(self):
        """测试设置"""
        # 创建模拟的管理器
        self.display_manager = Mock(spec=DisplayManager)
        self.audio_manager = Mock()
        self.connection_manager = Mock()
        
        # 创建交互流程
        self.interaction = InteractionFlow(
            self.display_manager,
            self.audio_manager,
            self.connection_manager
        )
    
    def test_initialization(self):
        """测试初始化"""
        self.assertEqual(self.interaction.current_state, InteractionState.STARTUP)
        self.assertFalse(self.interaction.is_running)
        self.assertFalse(self.interaction.shutdown_requested)
        self.assertEqual(self.interaction.connection_attempts, 0)
    
    def test_callback_setup(self):
        """测试回调设置"""
        # 验证回调已设置
        self.audio_manager.set_level_callback.assert_called_once()
        self.connection_manager.set_status_callback.assert_called_once()
        self.connection_manager.set_response_callback.assert_called_once()
    
    def test_send_text_to_server_success(self):
        """测试成功发送文本到服务器"""
        # 模拟连接状态
        self.connection_manager.is_connected.return_value = True
        self.connection_manager.send_text.return_value = True
        
        text = "测试文本"
        result = self.interaction.send_text_to_server(text)
        
        self.assertTrue(result)
        self.connection_manager.send_text.assert_called_once_with(text)
        self.display_manager.show_recognition_result.assert_called_once_with(text)
        self.display_manager.show_waiting_response.assert_called_once()
    
    def test_send_text_to_server_not_connected(self):
        """测试未连接时发送文本"""
        # 模拟未连接状态
        self.connection_manager.is_connected.return_value = False
        
        text = "测试文本"
        result = self.interaction.send_text_to_server(text)
        
        self.assertFalse(result)
        self.display_manager.show_error.assert_called_once()
    
    def test_send_text_to_server_send_failed(self):
        """测试发送失败"""
        # 模拟连接但发送失败
        self.connection_manager.is_connected.return_value = True
        self.connection_manager.send_text.return_value = False
        
        text = "测试文本"
        result = self.interaction.send_text_to_server(text)
        
        self.assertFalse(result)
        self.display_manager.show_error.assert_called()
    
    def test_process_server_response_text_only(self):
        """测试处理纯文本服务器响应"""
        response = ServerResponse(
            text="测试响应",
            has_audio=False,
            error=False
        )
        
        self.interaction._process_server_response(response)
        
        self.display_manager.show_server_response.assert_called_once_with("测试响应", False)
        self.audio_manager.play_audio_async.assert_not_called()
    
    def test_process_server_response_with_audio(self):
        """测试处理包含音频的服务器响应"""
        response = ServerResponse(
            text="测试响应",
            audio_data=b"fake_audio_data",
            sample_rate=16000,
            has_audio=True,
            error=False
        )
        
        self.interaction._process_server_response(response)
        
        self.display_manager.show_server_response.assert_called_once_with("测试响应", True)
        self.audio_manager.play_audio_async.assert_called_once_with(b"fake_audio_data", 16000)
    
    def test_process_server_response_error(self):
        """测试处理错误响应"""
        response = ServerResponse(
            text="错误信息",
            error=True
        )
        
        self.interaction._process_server_response(response)
        
        self.display_manager.show_error.assert_called_once_with("错误信息", "服务器错误")
        self.display_manager.show_server_response.assert_not_called()
    
    def test_state_management(self):
        """测试状态管理"""
        # 测试状态获取
        self.assertEqual(self.interaction.get_current_state(), InteractionState.STARTUP)
        
        # 测试对话状态
        self.assertFalse(self.interaction.is_conversation_active())
        
        # 测试连接尝试次数
        self.assertEqual(self.interaction.get_connection_attempts(), 0)
    
    def test_callback_setters(self):
        """测试回调设置器"""
        audio_callback = Mock()
        recognition_callback = Mock()
        response_callback = Mock()
        
        self.interaction.set_audio_level_callback(audio_callback)
        self.interaction.set_recognition_callback(recognition_callback)
        self.interaction.set_response_callback(response_callback)
        
        self.assertEqual(self.interaction.audio_level_callback, audio_callback)
        self.assertEqual(self.interaction.recognition_callback, recognition_callback)
        self.assertEqual(self.interaction.response_callback, response_callback)
    
    def test_shutdown_handling(self):
        """测试关闭处理"""
        self.interaction.is_running = True
        self.interaction.conversation_active = True
        
        self.interaction._handle_shutdown()
        
        self.assertEqual(self.interaction.current_state, InteractionState.SHUTDOWN)
        self.assertTrue(self.interaction.shutdown_requested)
        self.assertFalse(self.interaction.conversation_active)
        self.assertFalse(self.interaction.is_running)


if __name__ == '__main__':
    unittest.main()