"""
连接管理器测试

测试ConnectionManager的基本功能和响应处理。
"""

import unittest
import json
import time
from unittest.mock import Mock, patch, MagicMock

from .manager import ConnectionManager, ConnectionStatus, ServerResponse
from .response_handler import ResponseHandler, ProcessedResponse, ResponseType
from ..config.models import ConnectionConfig


class TestConnectionManager(unittest.TestCase):
    """连接管理器测试类"""
    
    def setUp(self):
        """测试设置"""
        self.config = ConnectionConfig(
            hostname="localhost",
            port=8080,
            connection_mode="websocket",
            timeout=10
        )
        self.manager = ConnectionManager(self.config)
    
    def tearDown(self):
        """测试清理"""
        if self.manager.is_connected():
            self.manager.disconnect()
    
    def test_initialization(self):
        """测试初始化"""
        self.assertEqual(self.manager.status, ConnectionStatus.DISCONNECTED)
        self.assertEqual(self.manager.config.hostname, "localhost")
        self.assertEqual(self.manager.config.port, 8080)
        self.assertFalse(self.manager.is_connected())
    
    def test_status_callback(self):
        """测试状态回调"""
        callback_mock = Mock()
        self.manager.set_status_callback(callback_mock)
        
        # 触发状态变化
        self.manager._update_status(ConnectionStatus.CONNECTING)
        
        callback_mock.assert_called_once_with(ConnectionStatus.CONNECTING)
        self.assertEqual(self.manager.status, ConnectionStatus.CONNECTING)
    
    def test_response_callback(self):
        """测试响应回调"""
        callback_mock = Mock()
        self.manager.set_response_callback(callback_mock)
        
        # 创建测试响应
        response = ServerResponse(
            text="测试响应",
            has_audio=False,
            timestamp=time.time()
        )
        
        # 通知响应
        self.manager._notify_response(response)
        
        # 验证回调被调用
        callback_mock.assert_called_once_with(response)
    
    def test_config_validation(self):
        """测试配置验证"""
        # 有效配置
        valid_config = ConnectionConfig(
            hostname="example.com",
            port=443,
            connection_mode="websocket"
        )
        self.assertTrue(valid_config.validate())
        
        # 无效端口
        invalid_config = ConnectionConfig(
            hostname="example.com",
            port=70000,  # 无效端口
            connection_mode="websocket"
        )
        self.assertFalse(invalid_config.validate())
        
        # 无效连接模式
        invalid_mode_config = ConnectionConfig(
            hostname="example.com",
            port=8080,
            connection_mode="invalid_mode"
        )
        self.assertFalse(invalid_mode_config.validate())
    
    def test_receive_response_when_disconnected(self):
        """测试断开连接时接收响应"""
        response = self.manager.receive_response()
        self.assertIsNone(response)
    
    def test_send_text_when_disconnected(self):
        """测试断开连接时发送文本"""
        result = self.manager.send_text("测试消息")
        self.assertFalse(result)
    
    def test_get_connection_status(self):
        """测试获取连接状态"""
        status = self.manager.get_connection_status()
        self.assertEqual(status, ConnectionStatus.DISCONNECTED)
    
    def test_response_statistics(self):
        """测试响应统计"""
        stats = self.manager.get_response_statistics()
        self.assertIsInstance(stats, dict)
        self.assertIn("total_responses", stats)
    
    def test_pending_sessions(self):
        """测试待处理会话"""
        sessions = self.manager.get_pending_sessions()
        self.assertIsInstance(sessions, list)
    
    def test_clear_pending_responses(self):
        """测试清理待处理响应"""
        # 这应该不会抛出异常
        self.manager.clear_pending_responses()


class TestResponseHandler(unittest.TestCase):
    """响应处理器测试类"""
    
    def setUp(self):
        """测试设置"""
        self.handler = ResponseHandler()
        self.text_callback_mock = Mock()
        self.audio_callback_mock = Mock()
        self.error_callback_mock = Mock()
        
        self.handler.set_text_callback(self.text_callback_mock)
        self.handler.set_audio_callback(self.audio_callback_mock)
        self.handler.set_error_callback(self.error_callback_mock)
    
    def test_text_response_processing(self):
        """测试文本响应处理"""
        raw_data = {
            "type": "text_response",
            "text": "测试文本响应",
            "has_audio": False,
            "session_id": "test_session"
        }
        
        response = self.handler.process_raw_response(raw_data)
        
        self.assertIsNotNone(response)
        self.assertEqual(response.response_type, ResponseType.TEXT)
        self.assertEqual(response.text, "测试文本响应")
        self.assertFalse(response.has_audio)
        self.text_callback_mock.assert_called_once()
    
    def test_audio_response_processing(self):
        """测试音频响应处理"""
        import base64
        
        # 创建测试音频数据
        test_audio = b"fake_audio_data"
        audio_b64 = base64.b64encode(test_audio).decode()
        
        raw_data = {
            "type": "audio_response",
            "text": "音频响应",
            "has_audio": True,
            "audio_data": audio_b64,
            "sample_rate": 16000,
            "session_id": "test_session"
        }
        
        response = self.handler.process_raw_response(raw_data)
        
        self.assertIsNotNone(response)
        self.assertEqual(response.response_type, ResponseType.TEXT_WITH_AUDIO)
        self.assertTrue(response.has_audio)
        self.assertEqual(response.audio_data, test_audio)
        self.assertEqual(response.sample_rate, 16000)
        self.audio_callback_mock.assert_called_once()
    
    def test_error_response_processing(self):
        """测试错误响应处理"""
        raw_data = {
            "type": "error",
            "message": "测试错误消息"
        }
        
        response = self.handler.process_raw_response(raw_data)
        
        self.assertIsNotNone(response)
        self.assertEqual(response.response_type, ResponseType.ERROR)
        self.assertTrue(response.error)
        self.assertIn("测试错误消息", response.text)
        self.error_callback_mock.assert_called_once()
    
    def test_chunked_audio_processing(self):
        """测试分块音频处理"""
        import base64
        
        # 创建测试音频数据并分块
        test_audio = b"this_is_a_test_audio_data_that_will_be_chunked"
        audio_b64 = base64.b64encode(test_audio).decode()
        
        # 分成两块
        chunk1 = audio_b64[:len(audio_b64)//2]
        chunk2 = audio_b64[len(audio_b64)//2:]
        
        # 首先发送音频响应（分块模式）
        initial_response = {
            "type": "audio_response",
            "text": "分块音频响应",
            "has_audio": True,
            "chunked_audio": True,
            "session_id": "chunked_session"
        }
        
        response1 = self.handler.process_raw_response(initial_response)
        self.assertIsNone(response1)  # 应该返回None，等待块数据
        
        # 发送第一个音频块
        chunk1_data = {
            "type": "audio_chunk",
            "session_id": "chunked_session",
            "chunk_index": 0,
            "total_chunks": 2,
            "chunk_data": chunk1
        }
        
        response2 = self.handler.process_raw_response(chunk1_data)
        self.assertIsNone(response2)  # 还没有收到所有块
        
        # 发送第二个音频块
        chunk2_data = {
            "type": "audio_chunk",
            "session_id": "chunked_session",
            "chunk_index": 1,
            "total_chunks": 2,
            "chunk_data": chunk2
        }
        
        response3 = self.handler.process_raw_response(chunk2_data)
        
        # 现在应该返回完整的响应
        self.assertIsNotNone(response3)
        self.assertEqual(response3.response_type, ResponseType.TEXT_WITH_AUDIO)
        self.assertTrue(response3.has_audio)
        self.assertEqual(response3.audio_data, test_audio)
        self.audio_callback_mock.assert_called_once()
    
    def test_statistics(self):
        """测试统计信息"""
        stats = self.handler.get_statistics()
        
        self.assertIsInstance(stats, dict)
        self.assertIn("total_responses", stats)
        self.assertIn("text_responses", stats)
        self.assertIn("audio_responses", stats)
        self.assertIn("error_responses", stats)
    
    def test_session_management(self):
        """测试会话管理"""
        # 初始状态
        sessions = self.handler.get_pending_sessions()
        self.assertEqual(len(sessions), 0)
        
        # 开始分块音频会话
        initial_response = {
            "type": "audio_response",
            "text": "测试会话",
            "has_audio": True,
            "chunked_audio": True,
            "session_id": "test_session_mgmt"
        }
        
        self.handler.process_raw_response(initial_response)
        
        # 检查待处理会话
        sessions = self.handler.get_pending_sessions()
        self.assertEqual(len(sessions), 1)
        self.assertIn("test_session_mgmt", sessions)
        
        # 取消会话
        cancelled = self.handler.cancel_session("test_session_mgmt")
        self.assertTrue(cancelled)
        
        # 检查会话已清理
        sessions = self.handler.get_pending_sessions()
        self.assertEqual(len(sessions), 0)


if __name__ == '__main__':
    unittest.main()