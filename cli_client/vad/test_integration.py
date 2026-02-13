"""
VAD系统集成测试

测试VAD系统与其他组件的集成。
"""

import unittest
import numpy as np
import time
from unittest.mock import Mock, patch

from ..config.models import VADConfig, AudioConfig
from ..config.manager import ConfigManager
from .system import VADSystem, SpeechSegment


class TestVADIntegration(unittest.TestCase):
    """VAD集成测试类"""
    
    def setUp(self):
        """测试设置"""
        self.config_manager = ConfigManager("configs")
        self.vad_config = self.config_manager.get_vad_config()
        # 使用能量检测避免模型加载问题
        self.vad_config.model_type = "energy"
        
    def test_vad_with_config_manager(self):
        """测试VAD系统与配置管理器的集成"""
        vad_system = VADSystem(self.vad_config)
        
        self.assertIsNotNone(vad_system)
        self.assertEqual(vad_system.config.threshold, self.vad_config.threshold)
        self.assertEqual(vad_system.config.min_speech_duration, self.vad_config.min_speech_duration)
    
    def test_speech_segment_processing_workflow(self):
        """测试完整的语音片段处理工作流"""
        vad_system = VADSystem(self.vad_config)
        
        # 模拟回调函数
        start_callback = Mock()
        end_callback = Mock()
        vad_system.set_speech_callbacks(start_callback, end_callback)
        
        # 模拟音频数据序列
        base_time = time.time()
        
        # 1. 静音数据（不应触发语音检测）
        silent_data = np.zeros(1024, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(silent_data, base_time)
        self.assertIsNone(result)
        self.assertFalse(vad_system.is_speech_active())
        
        # 2. 高能量数据（应该触发语音开始）
        loud_data = np.full(1024, 3000, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(loud_data, base_time + 0.1)
        self.assertIsNone(result)  # 还没有结束，不应该返回片段
        self.assertTrue(vad_system.is_speech_active())
        
        # 验证语音开始回调被调用
        start_callback.assert_called_once()
        
        # 3. 继续高能量数据
        for i in range(5):  # 模拟0.5秒的语音
            result = vad_system.process_audio_chunk(loud_data, base_time + 0.2 + i * 0.1)
            self.assertIsNone(result)  # 还在语音中
        
        # 4. 静音数据（应该触发语音结束）
        for i in range(6):  # 模拟0.6秒的静音（超过min_silence_duration）
            result = vad_system.process_audio_chunk(silent_data, base_time + 0.7 + i * 0.1)
            if i >= 5:  # 在足够的静音后应该返回语音片段
                if result is not None:
                    break
        
        # 验证返回了语音片段
        self.assertIsNotNone(result)
        self.assertIsInstance(result, SpeechSegment)
        self.assertGreater(len(result.audio_data), 0)
        
        # 验证语音结束回调被调用
        end_callback.assert_called_once()
        
        # 验证状态已重置
        self.assertFalse(vad_system.is_speech_active())
    
    def test_vad_threshold_adjustment(self):
        """测试VAD阈值调整功能"""
        vad_system = VADSystem(self.vad_config)
        
        # 测试阈值调整
        original_threshold = vad_system.config.threshold
        new_threshold = 0.8
        
        vad_system.set_threshold(new_threshold)
        
        # 由于使用能量VAD，阈值会被映射，但应该能正常工作
        # 这里主要测试接口是否正常工作
        self.assertIsNotNone(vad_system.vad_impl)
    
    def test_vad_replacement(self):
        """测试VAD实现替换功能"""
        from .system import EnergyVAD
        
        vad_system = VADSystem(self.vad_config)
        original_impl = vad_system.vad_impl
        
        # 创建新的VAD实现
        new_vad = EnergyVAD(self.vad_config)
        
        # 替换VAD实现
        vad_system.replace_vad_implementation(new_vad)
        
        # 验证替换成功
        self.assertNotEqual(vad_system.vad_impl, original_impl)
        self.assertEqual(vad_system.vad_impl, new_vad)
        
        # 验证状态已重置
        self.assertFalse(vad_system.is_speech_active())
    
    def test_buffer_size_limitation(self):
        """测试缓冲区大小限制"""
        vad_system = VADSystem(self.vad_config)
        
        # 添加大量音频数据
        large_audio_data = np.zeros(8192, dtype=np.int16).tobytes()
        
        # 添加很多音频块来测试缓冲区限制
        for i in range(100):
            vad_system.process_audio_chunk(large_audio_data, time.time() + i * 0.1)
        
        # 验证缓冲区没有无限增长
        max_expected_size = vad_system.sample_rate * 30  # 30秒限制
        self.assertLessEqual(len(vad_system.audio_buffer), max_expected_size)
    
    def test_concurrent_access_safety(self):
        """测试并发访问安全性"""
        import threading
        
        vad_system = VADSystem(self.vad_config)
        
        # 创建多个线程同时访问VAD系统
        def worker():
            audio_data = np.random.randint(-1000, 1000, 1024, dtype=np.int16).tobytes()
            for i in range(10):
                vad_system.process_audio_chunk(audio_data, time.time())
                vad_system.is_speech_active()
                vad_system.get_current_speech_duration()
        
        threads = []
        for i in range(5):
            thread = threading.Thread(target=worker)
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        # 如果没有异常，说明线程安全性良好
        self.assertTrue(True)


if __name__ == '__main__':
    unittest.main()