"""
Whisper引擎测试

测试Whisper语音识别引擎的核心功能。
"""

import unittest
import numpy as np
import time
import threading
from unittest.mock import Mock, patch, MagicMock

from .engine import WhisperEngine, SpeechSegment, TranscriptionResult
from ..config.models import WhisperConfig


class TestWhisperEngine(unittest.TestCase):
    """Whisper引擎测试类"""
    
    def setUp(self):
        """测试前准备"""
        self.config = WhisperConfig(
            model_size="tiny",
            language="zh",
            device="cpu",
            fp16=False,
            enabled=True
        )
        self.engine = WhisperEngine(self.config)
    
    def tearDown(self):
        """测试后清理"""
        if hasattr(self.engine, 'stop_async_processing'):
            self.engine.stop_async_processing()
    
    def test_engine_initialization(self):
        """测试引擎初始化"""
        self.assertIsNotNone(self.engine)
        self.assertEqual(self.engine.config.model_size, "tiny")
        self.assertEqual(self.engine.config.language, "zh")
        self.assertFalse(self.engine.running)
        self.assertIsNone(self.engine.model)
    
    @patch('whisper.load_model')
    def test_load_model_success(self, mock_load_model):
        """测试模型加载成功"""
        # 模拟成功加载模型
        mock_model = Mock()
        mock_load_model.return_value = mock_model
        
        result = self.engine.load_model()
        
        self.assertTrue(result)
        self.assertIsNotNone(self.engine.model)
        mock_load_model.assert_called_once_with("tiny", device="cpu")
    
    @patch('whisper.load_model')
    def test_load_model_failure_with_fallback(self, mock_load_model):
        """测试模型加载失败时的备用方案"""
        # 第一次调用失败，第二次成功（备用模型）
        mock_model = Mock()
        mock_load_model.side_effect = [Exception("加载失败"), mock_model]
        
        result = self.engine.load_model("large")
        
        self.assertTrue(result)
        self.assertEqual(self.engine.config.model_size, "tiny")
        self.assertEqual(self.engine.config.device, "cpu")
        self.assertEqual(mock_load_model.call_count, 2)
    
    @patch('whisper.load_model')
    def test_load_model_complete_failure(self, mock_load_model):
        """测试模型加载完全失败"""
        # 所有加载尝试都失败
        mock_load_model.side_effect = Exception("加载失败")
        
        result = self.engine.load_model()
        
        self.assertFalse(result)
        self.assertIsNone(self.engine.model)
    
    def test_prepare_audio_int16(self):
        """测试int16音频数据准备"""
        # 创建int16音频数据
        audio_data = np.array([1000, -1000, 2000, -2000], dtype=np.int16)
        
        result = self.engine._prepare_audio(audio_data)
        
        self.assertEqual(result.dtype, np.float32)
        self.assertTrue(np.all(np.abs(result) <= 1.0))
        # 检查最小长度填充
        self.assertGreaterEqual(len(result), int(0.1 * 16000))
    
    def test_prepare_audio_float32(self):
        """测试float32音频数据准备"""
        # 创建float32音频数据
        audio_data = np.array([0.5, -0.5, 0.8, -0.8], dtype=np.float32)
        
        result = self.engine._prepare_audio(audio_data)
        
        self.assertEqual(result.dtype, np.float32)
        # 检查最小长度填充
        self.assertGreaterEqual(len(result), int(0.1 * 16000))
    
    def test_prepare_audio_max_length(self):
        """测试音频数据最大长度限制"""
        # 创建超长音频数据（超过30秒）
        long_audio = np.random.random(int(35 * 16000)).astype(np.float32)
        
        result = self.engine._prepare_audio(long_audio)
        
        # 应该被截断到30秒
        self.assertEqual(len(result), int(30 * 16000))
    
    def test_prepare_audio_empty(self):
        """测试空音频数据处理"""
        audio_data = np.array([], dtype=np.float32)
        
        result = self.engine._prepare_audio(audio_data)
        
        # 应该填充到最小长度
        self.assertGreaterEqual(len(result), int(0.1 * 16000))
    
    def test_get_transcription_options(self):
        """测试转录选项生成"""
        options = self.engine._get_transcription_options()
        
        self.assertEqual(options["task"], "transcribe")
        self.assertEqual(options["language"], "zh")
        self.assertFalse(options["fp16"])  # CPU设备应该为False
    
    def test_get_transcription_options_auto_language(self):
        """测试自动语言检测选项"""
        self.engine.config.language = "auto"
        
        options = self.engine._get_transcription_options()
        
        self.assertNotIn("language", options)
    
    def test_calculate_confidence_with_segments(self):
        """测试基于segments的置信度计算"""
        result = {
            "segments": [
                {
                    "avg_logprob": -0.5,
                    "tokens": [1, 2, 3]
                },
                {
                    "avg_logprob": -0.3,
                    "tokens": [4, 5]
                }
            ]
        }
        
        confidence = self.engine._calculate_confidence(result)
        
        self.assertGreater(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)
    
    def test_calculate_confidence_no_speech(self):
        """测试基于no_speech_prob的置信度计算"""
        result = {
            "no_speech_prob": 0.2
        }
        
        confidence = self.engine._calculate_confidence(result)
        
        self.assertEqual(confidence, 0.8)  # 1.0 - 0.2
    
    def test_calculate_confidence_fallback(self):
        """测试置信度计算的备用方案"""
        result = {}
        
        confidence = self.engine._calculate_confidence(result)
        
        self.assertEqual(confidence, 0.5)  # 默认值
    
    def test_process_result(self):
        """测试结果处理"""
        whisper_result = {
            "text": "  测试文本  ",
            "language": "zh",
            "segments": [
                {
                    "avg_logprob": -0.5,
                    "tokens": [1, 2, 3]
                }
            ]
        }
        
        result = self.engine._process_result(whisper_result, 1.5)
        
        self.assertIsInstance(result, TranscriptionResult)
        self.assertEqual(result.text, "测试文本")  # 应该去除空白
        self.assertEqual(result.language, "zh")
        self.assertEqual(result.processing_time, 1.5)
        self.assertGreater(result.confidence, 0.0)
        self.assertGreater(result.timestamp, 0.0)
    
    def test_update_stats(self):
        """测试统计信息更新"""
        result = TranscriptionResult(
            text="测试",
            language="zh",
            confidence=0.8,
            processing_time=1.0,
            timestamp=time.time()
        )
        
        initial_total = self.engine.stats['total_recognitions']
        initial_successful = self.engine.stats['successful_recognitions']
        
        self.engine._update_stats(result, 1.0)
        
        self.assertEqual(
            self.engine.stats['total_recognitions'],
            initial_total + 1
        )
        self.assertEqual(
            self.engine.stats['successful_recognitions'],
            initial_successful + 1
        )
        self.assertGreater(self.engine.stats['average_processing_time'], 0.0)
    
    def test_update_stats_empty_result(self):
        """测试空结果的统计信息更新"""
        result = TranscriptionResult(
            text="",
            language="zh",
            confidence=0.5,
            processing_time=1.0,
            timestamp=time.time()
        )
        
        initial_total = self.engine.stats['total_recognitions']
        initial_successful = self.engine.stats['successful_recognitions']
        
        self.engine._update_stats(result, 1.0)
        
        self.assertEqual(
            self.engine.stats['total_recognitions'],
            initial_total + 1
        )
        # 空文本不应该增加成功计数
        self.assertEqual(
            self.engine.stats['successful_recognitions'],
            initial_successful
        )
    
    def test_set_language(self):
        """测试设置语言"""
        self.engine.set_language("en")
        
        self.assertEqual(self.engine.config.language, "en")
    
    def test_get_status(self):
        """测试获取状态"""
        status = self.engine.get_status()
        
        self.assertIn('model_loaded', status)
        self.assertIn('model_size', status)
        self.assertIn('language', status)
        self.assertIn('device', status)
        self.assertIn('async_running', status)
        self.assertIn('queue_size', status)
        self.assertIn('stats', status)
        
        self.assertFalse(status['model_loaded'])
        self.assertEqual(status['model_size'], "tiny")
        self.assertEqual(status['language'], "zh")
        self.assertFalse(status['async_running'])
    
    @patch('whisper.load_model')
    def test_start_async_processing_without_model(self, mock_load_model):
        """测试在没有模型时启动异步处理"""
        result = self.engine.start_async_processing()
        
        self.assertFalse(result)
        self.assertFalse(self.engine.running)
    
    @patch('whisper.load_model')
    def test_start_async_processing_success(self, mock_load_model):
        """测试成功启动异步处理"""
        # 先加载模型
        mock_model = Mock()
        mock_load_model.return_value = mock_model
        self.engine.load_model()
        
        result = self.engine.start_async_processing()
        
        self.assertTrue(result)
        self.assertTrue(self.engine.running)
        self.assertIsNotNone(self.engine.worker_thread)
        
        # 清理
        self.engine.stop_async_processing()
    
    @patch('whisper.load_model')
    def test_stop_async_processing(self, mock_load_model):
        """测试停止异步处理"""
        # 先启动异步处理
        mock_model = Mock()
        mock_load_model.return_value = mock_model
        self.engine.load_model()
        self.engine.start_async_processing()
        
        self.assertTrue(self.engine.running)
        
        # 停止异步处理
        self.engine.stop_async_processing()
        
        self.assertFalse(self.engine.running)
    
    def test_transcribe_async_without_running(self):
        """测试在未启动异步处理时进行异步转录"""
        speech_segment = SpeechSegment(
            audio_data=np.random.random(1000).astype(np.float32),
            start_time=0.0,
            end_time=1.0
        )
        
        result = self.engine.transcribe_async(speech_segment)
        
        self.assertFalse(result)
    
    def test_set_callbacks(self):
        """测试设置回调函数"""
        result_callback = Mock()
        error_callback = Mock()
        
        self.engine.set_result_callback(result_callback)
        self.engine.set_error_callback(error_callback)
        
        self.assertEqual(self.engine.result_callback, result_callback)
        self.assertEqual(self.engine.error_callback, error_callback)
    
    @patch('whisper.load_model')
    def test_transcribe_sync_success(self, mock_load_model):
        """测试同步转录成功"""
        # 设置模拟模型
        mock_model = Mock()
        mock_whisper_result = {
            "text": "测试文本",
            "language": "zh",
            "segments": [
                {
                    "avg_logprob": -0.5,
                    "tokens": [1, 2, 3]
                }
            ]
        }
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        # 加载模型
        self.engine.load_model()
        
        # 创建语音片段
        speech_segment = SpeechSegment(
            audio_data=np.random.random(8000).astype(np.float32),
            start_time=0.0,
            end_time=0.5
        )
        
        # 执行转录
        result = self.engine.transcribe(speech_segment)
        
        self.assertIsNotNone(result)
        self.assertIsInstance(result, TranscriptionResult)
        self.assertEqual(result.text, "测试文本")
        self.assertEqual(result.language, "zh")
        self.assertGreater(result.confidence, 0.0)
        self.assertGreater(result.processing_time, 0.0)
    
    def test_transcribe_sync_without_model(self):
        """测试在没有模型时进行同步转录"""
        speech_segment = SpeechSegment(
            audio_data=np.random.random(1000).astype(np.float32),
            start_time=0.0,
            end_time=1.0
        )
        
        result = self.engine.transcribe(speech_segment)
        
        self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()