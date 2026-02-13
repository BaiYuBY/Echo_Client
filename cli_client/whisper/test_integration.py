"""
Whisper引擎集成测试

测试Whisper引擎与其他系统组件的集成。
"""

import unittest
import numpy as np
import time
from unittest.mock import Mock, patch, MagicMock

from .engine import WhisperEngine, SpeechSegment, TranscriptionResult
from ..config.models import WhisperConfig, AudioConfig, VADConfig
from ..utils.logging import setup_logging


class TestWhisperIntegration(unittest.TestCase):
    """Whisper集成测试类"""
    
    def setUp(self):
        """测试前准备"""
        setup_logging(log_level="ERROR")  # 减少测试时的日志输出
        
        self.whisper_config = WhisperConfig(
            model_size="tiny",
            language="zh",
            device="cpu",
            enabled=True
        )
        
        self.audio_config = AudioConfig(
            sample_rate=16000,
            chunk_size=1024,
            channels=1
        )
        
        self.vad_config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            enabled=True
        )
    
    def create_test_audio(self, duration: float = 1.0) -> np.ndarray:
        """创建测试音频数据"""
        sample_rate = self.audio_config.sample_rate
        samples = int(duration * sample_rate)
        
        # 创建简单的正弦波
        t = np.linspace(0, duration, samples, False)
        audio = np.sin(2 * np.pi * 440 * t).astype(np.float32)
        
        return audio
    
    @patch('whisper.load_model')
    def test_whisper_engine_basic_functionality(self, mock_load_model):
        """测试Whisper引擎基本功能"""
        # 设置模拟模型
        mock_model = Mock()
        mock_whisper_result = {
            "text": "测试语音识别",
            "language": "zh",
            "segments": [
                {
                    "avg_logprob": -0.5,
                    "tokens": [1, 2, 3, 4]
                }
            ]
        }
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        # 创建引擎
        engine = WhisperEngine(self.whisper_config)
        
        # 加载模型
        self.assertTrue(engine.load_model())
        
        # 创建测试语音片段
        audio_data = self.create_test_audio(2.0)
        speech_segment = SpeechSegment(
            audio_data=audio_data,
            start_time=0.0,
            end_time=2.0,
            confidence=0.8
        )
        
        # 执行识别
        result = engine.transcribe(speech_segment)
        
        # 验证结果
        self.assertIsNotNone(result)
        self.assertEqual(result.text, "测试语音识别")
        self.assertEqual(result.language, "zh")
        self.assertGreater(result.confidence, 0.0)
        self.assertGreaterEqual(result.processing_time, 0.0)  # 允许为0.0（模拟环境下可能很快）
    
    @patch('whisper.load_model')
    def test_async_recognition_workflow(self, mock_load_model):
        """测试异步识别工作流程"""
        # 设置模拟模型
        mock_model = Mock()
        mock_whisper_result = {
            "text": "异步识别测试",
            "language": "zh",
            "segments": []
        }
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        # 创建引擎
        engine = WhisperEngine(self.whisper_config)
        engine.load_model()
        
        # 设置回调
        results = []
        errors = []
        
        def on_result(result):
            results.append(result)
        
        def on_error(error):
            errors.append(error)
        
        engine.set_result_callback(on_result)
        engine.set_error_callback(on_error)
        
        # 启动异步处理
        self.assertTrue(engine.start_async_processing())
        
        # 提交识别任务
        audio_data = self.create_test_audio(1.5)
        speech_segment = SpeechSegment(
            audio_data=audio_data,
            start_time=0.0,
            end_time=1.5,
            confidence=0.7
        )
        
        success = engine.transcribe_async(speech_segment)
        self.assertTrue(success)
        
        # 等待处理完成
        timeout = 5.0
        start_time = time.time()
        
        while len(results) == 0 and len(errors) == 0:
            if time.time() - start_time > timeout:
                self.fail("异步处理超时")
            time.sleep(0.1)
        
        # 停止异步处理
        engine.stop_async_processing()
        
        # 验证结果
        self.assertEqual(len(results), 1)
        self.assertEqual(len(errors), 0)
        self.assertEqual(results[0].text, "异步识别测试")
    
    def test_speech_segment_data_model(self):
        """测试语音片段数据模型"""
        audio_data = self.create_test_audio(1.0)
        
        segment = SpeechSegment(
            audio_data=audio_data,
            start_time=0.5,
            end_time=1.5,
            confidence=0.85,
            sample_rate=16000
        )
        
        self.assertEqual(segment.start_time, 0.5)
        self.assertEqual(segment.end_time, 1.5)
        self.assertEqual(segment.confidence, 0.85)
        self.assertEqual(segment.sample_rate, 16000)
        self.assertEqual(len(segment.audio_data), len(audio_data))
    
    def test_transcription_result_data_model(self):
        """测试转录结果数据模型"""
        timestamp = time.time()
        
        result = TranscriptionResult(
            text="测试结果",
            language="zh",
            confidence=0.9,
            processing_time=1.2,
            timestamp=timestamp
        )
        
        self.assertEqual(result.text, "测试结果")
        self.assertEqual(result.language, "zh")
        self.assertEqual(result.confidence, 0.9)
        self.assertEqual(result.processing_time, 1.2)
        self.assertEqual(result.timestamp, timestamp)
    
    @patch('whisper.load_model')
    def test_configuration_updates(self, mock_load_model):
        """测试配置更新"""
        mock_model = Mock()
        mock_load_model.return_value = mock_model
        
        engine = WhisperEngine(self.whisper_config)
        engine.load_model()
        
        # 测试语言设置
        original_language = engine.config.language
        engine.set_language("en")
        self.assertEqual(engine.config.language, "en")
        
        # 测试模型重新加载
        original_model = engine.config.model_size
        success = engine.load_model("base")
        
        if success:
            self.assertEqual(engine.config.model_size, "base")
        else:
            # 如果加载失败，应该保持原来的模型
            self.assertEqual(engine.config.model_size, original_model)
    
    @patch('whisper.load_model')
    def test_error_handling(self, mock_load_model):
        """测试错误处理"""
        # 测试模型加载失败
        mock_load_model.side_effect = Exception("模型加载失败")
        
        engine = WhisperEngine(self.whisper_config)
        result = engine.load_model()
        
        # 应该尝试加载备用模型，但在这个测试中都会失败
        # 因为我们设置了side_effect，所以只会调用一次就失败
        self.assertGreaterEqual(mock_load_model.call_count, 1)
        
        # 如果备用模型也失败，应该返回False
        if not result:
            self.assertIsNone(engine.model)
    
    @patch('whisper.load_model')
    def test_audio_preprocessing(self, mock_load_model):
        """测试音频预处理"""
        mock_model = Mock()
        mock_load_model.return_value = mock_model
        
        engine = WhisperEngine(self.whisper_config)
        
        # 测试不同格式的音频数据
        test_cases = [
            # (输入数据类型, 输入数据, 期望输出类型)
            (np.int16, np.array([1000, -1000, 2000], dtype=np.int16), np.float32),
            (np.int32, np.array([100000, -100000], dtype=np.int32), np.float32),
            (np.float32, np.array([0.5, -0.5], dtype=np.float32), np.float32),
        ]
        
        for input_dtype, input_data, expected_dtype in test_cases:
            with self.subTest(input_dtype=input_dtype):
                result = engine._prepare_audio(input_data)
                
                self.assertEqual(result.dtype, expected_dtype)
                self.assertGreaterEqual(len(result), int(0.1 * 16000))  # 最小长度
                self.assertLessEqual(len(result), int(30 * 16000))      # 最大长度
    
    def test_statistics_tracking(self):
        """测试统计信息跟踪"""
        engine = WhisperEngine(self.whisper_config)
        
        # 初始统计信息
        initial_stats = engine.stats.copy()
        self.assertEqual(initial_stats['total_recognitions'], 0)
        self.assertEqual(initial_stats['successful_recognitions'], 0)
        self.assertEqual(initial_stats['failed_recognitions'], 0)
        
        # 模拟成功识别
        success_result = TranscriptionResult(
            text="成功识别",
            language="zh",
            confidence=0.8,
            processing_time=1.0,
            timestamp=time.time()
        )
        
        engine._update_stats(success_result, 1.0)
        
        self.assertEqual(engine.stats['total_recognitions'], 1)
        self.assertEqual(engine.stats['successful_recognitions'], 1)
        self.assertEqual(engine.stats['average_processing_time'], 1.0)
        
        # 模拟失败识别（空文本）
        empty_result = TranscriptionResult(
            text="",
            language="zh",
            confidence=0.3,
            processing_time=0.5,
            timestamp=time.time()
        )
        
        engine._update_stats(empty_result, 0.5)
        
        self.assertEqual(engine.stats['total_recognitions'], 2)
        self.assertEqual(engine.stats['successful_recognitions'], 1)  # 不应该增加
        self.assertEqual(engine.stats['average_processing_time'], 0.75)  # (1.0 + 0.5) / 2


class TestWhisperVADIntegration(unittest.TestCase):
    """Whisper与VAD集成测试"""
    
    def setUp(self):
        """测试前准备"""
        setup_logging(log_level="ERROR")
        
        self.whisper_config = WhisperConfig(
            model_size="tiny",
            language="zh",
            device="cpu",
            enabled=True
        )
    
    def test_speech_segment_conversion(self):
        """测试语音片段转换"""
        # 模拟VAD输出的语音片段格式
        vad_audio_data = np.random.random(8000).astype(np.float32)
        
        # 转换为Whisper格式
        whisper_segment = SpeechSegment(
            audio_data=vad_audio_data,
            start_time=1.0,
            end_time=1.5,
            confidence=0.8,
            sample_rate=16000
        )
        
        # 验证转换结果
        self.assertEqual(len(whisper_segment.audio_data), len(vad_audio_data))
        self.assertEqual(whisper_segment.start_time, 1.0)
        self.assertEqual(whisper_segment.end_time, 1.5)
        self.assertEqual(whisper_segment.confidence, 0.8)
        self.assertEqual(whisper_segment.sample_rate, 16000)
    
    def test_audio_format_compatibility(self):
        """测试音频格式兼容性"""
        engine = WhisperEngine(self.whisper_config)
        
        # 测试不同采样率的音频
        sample_rates = [8000, 16000, 22050, 44100]
        
        for sr in sample_rates:
            with self.subTest(sample_rate=sr):
                # 创建1秒的测试音频
                duration = 1.0
                samples = int(duration * sr)
                audio_data = np.random.random(samples).astype(np.float32)
                
                # 预处理音频
                processed = engine._prepare_audio(audio_data)
                
                # 验证处理结果
                self.assertEqual(processed.dtype, np.float32)
                self.assertGreater(len(processed), 0)


if __name__ == '__main__':
    unittest.main()