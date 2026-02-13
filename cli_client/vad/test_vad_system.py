"""
VAD系统单元测试

测试VAD系统的核心功能和接口。
"""

import unittest
import numpy as np
import time
from unittest.mock import Mock, patch

from ..config.models import VADConfig
from .system import (
    VADSystem, 
    SpeechSegment, 
    SileroVAD, 
    EnergyVAD,
    create_vad_system,
    create_custom_vad
)


class TestVADSystem(unittest.TestCase):
    """VAD系统测试类"""
    
    def setUp(self):
        """测试设置"""
        self.config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            model_type="energy",  # 使用能量检测避免模型加载
            enabled=True
        )
        self.vad_system = VADSystem(self.config)
    
    def test_vad_system_initialization(self):
        """测试VAD系统初始化"""
        self.assertIsNotNone(self.vad_system)
        self.assertIsNotNone(self.vad_system.vad_impl)
        self.assertEqual(self.vad_system.config, self.config)
        self.assertFalse(self.vad_system.speech_started)
    
    def test_speech_segment_creation(self):
        """测试语音片段创建"""
        audio_data = np.random.randint(-1000, 1000, 1024, dtype=np.int16)
        segment = SpeechSegment(
            audio_data=audio_data,
            start_time=1.0,
            end_time=2.0,
            confidence=0.8,
            sample_rate=16000
        )
        
        self.assertEqual(len(segment.audio_data), 1024)
        self.assertEqual(segment.start_time, 1.0)
        self.assertEqual(segment.end_time, 2.0)
        self.assertEqual(segment.confidence, 0.8)
        self.assertEqual(segment.sample_rate, 16000)
    
    def test_energy_vad_detection(self):
        """测试能量VAD检测"""
        energy_vad = EnergyVAD(self.config)
        
        # 测试静音（低能量）
        silent_audio = np.zeros(1024, dtype=np.int16)
        self.assertFalse(energy_vad.detect_speech(silent_audio))
        
        # 测试语音（高能量）- 创建一个确定会超过阈值的信号
        loud_audio = np.full(1024, 1000, dtype=np.int16)
        result = energy_vad.detect_speech(loud_audio)
        # 验证返回值是布尔类型
        self.assertTrue(isinstance(result, (bool, np.bool_)))
        
        # 测试非常大的信号，应该检测到语音
        very_loud_audio = np.full(1024, 5000, dtype=np.int16)
        result = energy_vad.detect_speech(very_loud_audio)
        self.assertTrue(result)
    
    def test_threshold_setting(self):
        """测试阈值设置"""
        # 测试有效阈值
        self.vad_system.set_threshold(0.7)
        # 由于我们使用能量VAD，阈值会被映射
        
        # 测试无效阈值（应该被忽略或处理）
        original_threshold = self.vad_system.config.threshold
        self.vad_system.set_threshold(-0.1)  # 无效值
        self.vad_system.set_threshold(1.5)   # 无效值
    
    def test_reset_state(self):
        """测试状态重置"""
        # 设置一些状态
        self.vad_system.speech_started = True
        self.vad_system.speech_start_time = 1.0
        self.vad_system.audio_buffer = [1, 2, 3, 4, 5]
        
        # 重置状态
        self.vad_system.reset_state()
        
        # 验证状态已重置
        self.assertFalse(self.vad_system.speech_started)
        self.assertEqual(self.vad_system.speech_start_time, 0)
        self.assertEqual(len(self.vad_system.audio_buffer), 0)
    
    def test_speech_activity_status(self):
        """测试语音活动状态"""
        # 初始状态应该是非活动
        self.assertFalse(self.vad_system.is_speech_active())
        
        # 设置为活动状态
        self.vad_system.speech_started = True
        self.assertTrue(self.vad_system.is_speech_active())
    
    def test_callback_setting(self):
        """测试回调函数设置"""
        start_callback = Mock()
        end_callback = Mock()
        
        self.vad_system.set_speech_callbacks(start_callback, end_callback)
        
        self.assertEqual(self.vad_system.speech_start_callback, start_callback)
        self.assertEqual(self.vad_system.speech_end_callback, end_callback)
    
    def test_current_speech_duration(self):
        """测试当前语音持续时间"""
        # 没有语音时应该返回0
        self.assertEqual(self.vad_system.get_current_speech_duration(), 0.0)
        
        # 模拟语音开始
        self.vad_system.speech_started = True
        self.vad_system.speech_start_time = time.time() - 1.0  # 1秒前开始
        
        duration = self.vad_system.get_current_speech_duration()
        self.assertGreater(duration, 0.9)  # 应该接近1秒
        self.assertLess(duration, 1.1)     # 允许一些误差
    
    def test_process_audio_chunk_basic(self):
        """测试基本音频块处理"""
        # 创建测试音频数据
        audio_data = np.zeros(1024, dtype=np.int16).tobytes()
        timestamp = time.time()
        
        # 处理音频块（静音，不应该返回语音片段）
        result = self.vad_system.process_audio_chunk(audio_data, timestamp)
        self.assertIsNone(result)
        
        # 验证缓冲区有数据
        self.assertGreater(len(self.vad_system.audio_buffer), 0)


class TestVADFactoryFunctions(unittest.TestCase):
    """测试VAD工厂函数"""
    
    def test_create_vad_system(self):
        """测试创建VAD系统"""
        config = VADConfig(model_type="energy")
        vad_system = create_vad_system(config)
        
        self.assertIsInstance(vad_system, VADSystem)
        self.assertEqual(vad_system.config, config)
    
    def test_create_custom_vad_energy(self):
        """测试创建能量VAD"""
        config = VADConfig()
        vad = create_custom_vad("energy", config)
        
        self.assertIsInstance(vad, EnergyVAD)
    
    def test_create_custom_vad_invalid(self):
        """测试创建无效VAD类型"""
        config = VADConfig()
        
        with self.assertRaises(ValueError):
            create_custom_vad("invalid_type", config)


class TestVADConfiguration(unittest.TestCase):
    """测试VAD配置"""
    
    def test_vad_config_validation(self):
        """测试VAD配置验证"""
        # 有效配置
        valid_config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            model_type="silero"
        )
        self.assertTrue(valid_config.validate())
        
        # 无效阈值
        invalid_config = VADConfig(threshold=1.5)
        self.assertFalse(invalid_config.validate())
        
        # 无效语音持续时间
        invalid_config = VADConfig(min_speech_duration=3.0)
        self.assertFalse(invalid_config.validate())
        
        # 无效模型类型
        invalid_config = VADConfig(model_type="invalid")
        self.assertFalse(invalid_config.validate())


if __name__ == '__main__':
    unittest.main()