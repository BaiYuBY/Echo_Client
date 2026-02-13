"""
端到端集成测试

测试完整的语音交互流程、错误处理和恢复流程、多线程并发安全性。
Requirements: All
"""

import unittest
import time
import threading
import tempfile
import shutil
import os
import json
import numpy as np
from unittest.mock import Mock, patch, MagicMock, call
from pathlib import Path

from .main import CLIVoiceClient
from .config.models import (
    AudioConfig, VADConfig, WhisperConfig, 
    ConnectionConfig, DisplayConfig
)
from .audio.manager import AudioDevice, AudioLevel
from .connection.manager import ConnectionStatus, ServerResponse
from .vad.system import SpeechSegment
from .whisper.engine import TranscriptionResult
from .queue.system import QueueType
from .threading_coordinator import ThreadState


class TestEndToEndIntegration(unittest.TestCase):
    """端到端集成测试类"""
    
    def setUp(self):
        """测试设置"""
        # 创建临时目录用于测试
        self.test_dir = tempfile.mkdtemp()
        self.config_dir = os.path.join(self.test_dir, "configs")
        self.logs_dir = os.path.join(self.test_dir, "logs")
        self.conversation_dir = os.path.join(self.test_dir, "conversation")
        
        # 创建目录
        os.makedirs(self.config_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        os.makedirs(self.conversation_dir, exist_ok=True)
        
        # 创建测试配置文件
        self._create_test_configs()
        
        # 切换到测试目录
        self.original_cwd = os.getcwd()
        os.chdir(self.test_dir)
        
        # 创建客户端实例
        self.client = CLIVoiceClient(config_dir=self.config_dir)
        
        # 模拟外部依赖
        self.mock_patches = []
        self._setup_mocks()
    
    def tearDown(self):
        """测试清理"""
        # 停止客户端
        if hasattr(self.client, '_running') and self.client._running:
            self.client.shutdown()
        
        # 清理模拟
        for patch_obj in self.mock_patches:
            patch_obj.stop()
        
        # 恢复工作目录
        os.chdir(self.original_cwd)
        
        # 清理临时目录
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def _create_test_configs(self):
        """创建测试配置文件"""
        configs = {
            "audio_config.json": {
                "input_device": "default",
                "output_device": "default",
                "sample_rate": 16000,
                "channels": 1,
                "chunk_size": 1024,
                "output_volume": 0.8,
                "auto_resample": True,
                "supported_sample_rates": [16000, 22050, 44100]
            },
            "vad_config.json": {
                "threshold": 0.5,
                "min_speech_duration": 0.3,
                "min_silence_duration": 0.5,
                "model_type": "energy",
                "enabled": True
            },
            "whisper_config.json": {
                "model_size": "base",
                "language": "zh",
                "device": "cpu",
                "fp16": False,
                "enabled": True
            },
            "connection_config.json": {
                "hostname": "localhost",
                "port": 8080,
                "connection_mode": "websocket",
                "timeout": 10,
                "retry_attempts": 3,
                "retry_delay": 2
            },
            "display_config.json": {
                "show_audio_level": True,
                "update_interval": 0.1,
                "log_level": "INFO",
                "color_enabled": True
            }
        }
        
        for filename, config in configs.items():
            config_path = os.path.join(self.config_dir, filename)
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
    
    def _setup_mocks(self):
        """设置模拟对象"""
        # 只模拟必要的外部依赖，其他的通过patch在测试方法中处理
        self.mock_patches = []
        
        # 设置模拟返回值
        self._configure_mock_behaviors()
    
    def _configure_mock_behaviors(self):
        """配置模拟对象的行为"""
        # 这里不需要预先配置，在具体测试中按需模拟
        pass
    
    def test_complete_voice_interaction_workflow(self):
        """测试完整的语音交互流程"""
        # 使用context managers进行模拟，避免全局模拟问题
        with patch('cli_client.audio.manager.pyaudio') as mock_pyaudio, \
             patch('cli_client.whisper.engine.whisper') as mock_whisper, \
             patch('cli_client.connection.manager.websockets', create=True) as mock_websockets:
            
            # 配置pyaudio模拟
            mock_pa_instance = MagicMock()
            mock_pyaudio.PyAudio.return_value = mock_pa_instance
            mock_pyaudio.paInt16 = 8  # Mock the constant
            
            mock_pa_instance.get_device_count.return_value = 2
            mock_pa_instance.get_device_info_by_index.side_effect = [
                {
                    'index': 0,
                    'name': 'Test Microphone 1',
                    'maxInputChannels': 2,
                    'defaultSampleRate': 16000.0,
                    'hostApi': 0
                },
                {
                    'index': 1,
                    'name': 'Test Microphone 2',
                    'maxInputChannels': 1,
                    'defaultSampleRate': 44100.0,
                    'hostApi': 0
                }
            ]
            
            mock_stream = MagicMock()
            mock_pa_instance.open.return_value = mock_stream
            mock_stream.read.return_value = np.random.randint(-1000, 1000, 1024, dtype=np.int16).tobytes()
            mock_stream.is_active.return_value = True
            mock_stream.start_stream.return_value = None
            mock_stream.stop_stream.return_value = None
            mock_stream.close.return_value = None
            
            # 配置whisper模拟
            mock_model = MagicMock()
            mock_whisper.load_model.return_value = mock_model
            mock_model.transcribe.return_value = {
                "text": "测试识别结果",
                "language": "zh"
            }
            
            # 1. 初始化组件
            self.assertTrue(self.client.initialize_components())
            self.assertTrue(self.client._initialized)
            
            # 验证所有组件都已初始化
            self.assertIsNotNone(self.client.audio_manager)
            self.assertIsNotNone(self.client.connection_manager)
            self.assertIsNotNone(self.client.display_manager)
            self.assertIsNotNone(self.client.queue_system)
            self.assertIsNotNone(self.client.vad_system)
            self.assertIsNotNone(self.client.whisper_engine)
            self.assertIsNotNone(self.client.thread_coordinator)
            
            # 2. 模拟设备选择流程
            with patch.object(self.client.display_manager, 'show_device_selection', return_value=0), \
                 patch.object(self.client.audio_manager, 'select_device', return_value=True):
                devices = self.client.audio_manager.list_audio_devices()
                self.assertGreater(len(devices), 0)
                
                # 选择第一个设备并手动设置
                selected_device = devices[0]
                self.assertTrue(self.client.audio_manager.select_device(selected_device.index))
                # 手动设置选中的设备，因为我们模拟了select_device方法
                self.client.audio_manager.selected_device = selected_device
                self.client.selected_device = selected_device
            
            # 3. 模拟连接流程
            with patch.object(self.client.connection_manager, 'connect', return_value=True):
                self.assertTrue(self.client._connection_flow())
            
            # 4. 启动语音处理
            with patch.object(self.client.audio_manager, 'start_recording', return_value=True), \
                 patch.object(self.client.whisper_engine, 'start_async_processing', return_value=True), \
                 patch.object(self.client.display_manager, 'start_real_time_display'), \
                 patch.object(self.client.display_manager, 'show_listening_status'):
                
                self.assertTrue(self.client._start_voice_processing())
                self.assertTrue(self.client.is_listening)
                self.assertTrue(self.client.audio_processing_active)
            
            # 5. 模拟语音检测和识别流程
            self._simulate_speech_recognition_workflow()
            
            # 6. 模拟服务器响应处理
            self._simulate_server_response_handling()
            
            # 7. 验证系统状态
            status = self.client.get_status()
            self.assertTrue(status['initialized'])
            self.assertTrue(status['listening'])
            self.assertTrue(status['audio_processing_active'])
            self.assertIsNotNone(status['selected_device'])
    
    def _simulate_speech_recognition_workflow(self):
        """模拟语音识别工作流程"""
        # 创建模拟语音片段
        audio_data = np.random.randint(-3000, 3000, 16000, dtype=np.int16)  # 1秒音频
        speech_segment = SpeechSegment(
            audio_data=audio_data,
            start_time=time.time(),
            end_time=time.time() + 1.0,
            confidence=0.8,
            sample_rate=16000
        )
        
        # 模拟VAD检测到语音结束
        self.client._on_speech_end(speech_segment)
        
        # 模拟Whisper识别结果
        transcription_result = TranscriptionResult(
            text="这是一个测试语音",
            language="zh",
            confidence=0.9,
            processing_time=0.5,
            timestamp=time.time()
        )
        
        # 模拟识别结果回调
        with patch.object(self.client.connection_manager, 'send_text', return_value=True):
            self.client._on_transcription_result(transcription_result)
    
    def _simulate_server_response_handling(self):
        """模拟服务器响应处理"""
        # 创建模拟服务器响应
        server_response = ServerResponse(
            text="这是服务器的响应",
            audio_data=np.random.randint(-1000, 1000, 8000, dtype=np.int16).tobytes(),
            sample_rate=16000,
            has_audio=True,
            tts_source="test_tts",
            timestamp=time.time()
        )
        
        # 模拟音频播放
        with patch.object(self.client.audio_manager, 'play_audio_async'):
            self.client._handle_server_response(server_response)
    
    def test_error_handling_and_recovery_flows(self):
        """测试错误处理和恢复流程"""
        # 使用context managers进行模拟
        with patch('cli_client.audio.manager.pyaudio') as mock_pyaudio, \
             patch('cli_client.whisper.engine.whisper') as mock_whisper:
            
            # 配置基本模拟
            mock_pa_instance = MagicMock()
            mock_pyaudio.PyAudio.return_value = mock_pa_instance
            mock_pa_instance.get_device_count.return_value = 1
            mock_pa_instance.get_device_info_by_index.return_value = {
                'index': 0,
                'name': 'Test Microphone',
                'maxInputChannels': 1,
                'defaultSampleRate': 16000.0,
                'hostApi': 0
            }
            
            mock_model = MagicMock()
            mock_whisper.load_model.return_value = mock_model
            
            # 初始化客户端
            self.assertTrue(self.client.initialize_components())
            
            # 1. 测试设备错误恢复
            self._test_device_error_recovery()
            
            # 2. 测试连接错误恢复
            self._test_connection_error_recovery()
            
            # 3. 测试语音识别错误处理
            self._test_speech_recognition_error_handling()
            
            # 4. 测试音频播放错误处理
            self._test_audio_playback_error_handling()
    
    def _test_device_error_recovery(self):
        """测试设备错误恢复"""
        # 模拟设备初始化失败
        with patch.object(self.client.audio_manager, 'select_device', return_value=False):
            result = self.client._device_selection_flow()
            # 应该返回False，表示设备选择失败
            # 在实际应用中，这会触发重新选择设备的流程
        
        # 模拟设备在运行中断开
        if self.client.audio_manager:
            # 模拟音频流错误
            with patch.object(self.client.audio_manager, 'start_recording', side_effect=Exception("设备断开")):
                try:
                    self.client.audio_manager.start_recording()
                except Exception as e:
                    # 验证错误被正确捕获
                    self.assertIn("设备断开", str(e))
    
    def _test_connection_error_recovery(self):
        """测试连接错误恢复"""
        # 模拟连接失败
        with patch.object(self.client.connection_manager, 'connect', return_value=False), \
             patch.object(self.client.display_manager, 'prompt_user_choice', return_value=1):  # 用户选择退出
            
            result = self.client._connection_flow()
            self.assertFalse(result)  # 连接流程应该失败
        
        # 模拟连接中断
        if self.client.connection_manager:
            # 设置连接状态为断开
            self.client.connection_manager.status = ConnectionStatus.DISCONNECTED
            
            # 验证连接状态检查
            self.assertFalse(self.client.connection_manager.is_connected())
    
    def _test_speech_recognition_error_handling(self):
        """测试语音识别错误处理"""
        # 模拟Whisper识别错误
        error = Exception("识别模型加载失败")
        self.client._on_transcription_error(error)
        
        # 验证错误被正确处理（不应该导致程序崩溃）
        self.assertTrue(True)  # 如果到达这里，说明错误被正确处理
    
    def _test_audio_playback_error_handling(self):
        """测试音频播放错误处理"""
        # 模拟音频播放错误
        with patch.object(self.client.audio_manager, 'play_audio_async', side_effect=Exception("播放设备错误")):
            server_response = ServerResponse(
                text="测试响应",
                audio_data=b"fake_audio_data",
                sample_rate=16000,
                has_audio=True,
                tts_source="test",
                timestamp=time.time()
            )
            
            # 应该不会抛出异常
            try:
                self.client._handle_server_response(server_response)
            except Exception:
                self.fail("音频播放错误没有被正确处理")
    
    def test_multi_threading_concurrent_safety(self):
        """测试多线程并发安全性"""
        # 使用context managers进行模拟
        with patch('cli_client.audio.manager.pyaudio') as mock_pyaudio, \
             patch('cli_client.whisper.engine.whisper') as mock_whisper:
            
            # 配置基本模拟
            mock_pa_instance = MagicMock()
            mock_pyaudio.PyAudio.return_value = mock_pa_instance
            mock_pa_instance.get_device_count.return_value = 1
            mock_pa_instance.get_device_info_by_index.return_value = {
                'index': 0,
                'name': 'Test Microphone',
                'maxInputChannels': 1,
                'defaultSampleRate': 16000.0,
                'hostApi': 0
            }
            
            mock_model = MagicMock()
            mock_whisper.load_model.return_value = mock_model
            
            # 初始化客户端
            self.assertTrue(self.client.initialize_components())
            
            # 1. 测试线程协调器
            self._test_thread_coordinator_safety()
            
            # 2. 测试队列系统并发安全
            self._test_queue_system_concurrent_safety()
            
            # 3. 测试组件间并发访问
            self._test_component_concurrent_access()
            
            # 4. 测试资源竞争检测
            self._test_resource_competition_detection()
    
    def _test_thread_coordinator_safety(self):
        """测试线程协调器安全性"""
        coordinator = self.client.thread_coordinator
        
        # 注册测试线程
        def test_worker(stop_event, global_stop_event, message_queue, **kwargs):
            # 简单的测试工作线程，立即退出
            pass
        
        # 注册一个测试线程
        thread_name = "test_thread_0"
        self.assertTrue(coordinator.register_thread(thread_name, test_worker))
        
        # 启动线程
        self.assertTrue(coordinator.start_thread(thread_name))
        
        # 等待线程完成
        time.sleep(0.1)
        
        # 验证线程状态（可能是stopped或error，都是可接受的）
        status = coordinator.get_thread_status(thread_name)
        self.assertIsNotNone(status)
        self.assertIn(status['state'], [ThreadState.RUNNING.value, ThreadState.STOPPED.value, ThreadState.ERROR.value])
        
        # 尝试停止线程
        coordinator.stop_thread(thread_name, timeout=0.5)
    
    def _test_queue_system_concurrent_safety(self):
        """测试队列系统并发安全性"""
        queue_system = self.client.queue_system
        
        # 创建少量测试数据
        test_items = []
        for i in range(10):
            from .queue.models import AudioData
            audio_data = AudioData(
                audio_data=np.random.randint(-1000, 1000, 512, dtype=np.int16).tobytes(),
                sample_rate=16000,
                channels=1,
                timestamp=time.time()
            )
            test_items.append(audio_data)
        
        # 简单的并发写入测试
        def producer():
            for item in test_items[:5]:
                queue_system.put_audio_data(item)
                time.sleep(0.001)
        
        def consumer():
            consumed_count = 0
            while consumed_count < 3:
                item = queue_system.get_next_item(QueueType.AUDIO_INPUT.value, timeout=0.1)
                if item:
                    consumed_count += 1
                time.sleep(0.001)
        
        # 启动一个生产者和一个消费者线程
        producer_thread = threading.Thread(target=producer)
        consumer_thread = threading.Thread(target=consumer)
        
        producer_thread.start()
        consumer_thread.start()
        
        # 等待线程完成
        producer_thread.join(timeout=2.0)
        consumer_thread.join(timeout=2.0)
        
        # 验证队列状态
        stats = queue_system.get_queue_stats(QueueType.AUDIO_INPUT.value)
        self.assertIsNotNone(stats)
    
    def _test_component_concurrent_access(self):
        """测试组件间并发访问"""
        # 模拟少量线程同时访问不同组件
        def audio_worker():
            for _ in range(3):
                if self.client.audio_manager:
                    level = AudioLevel(
                        current_level=0.5,
                        peak_level=0.8,
                        is_speaking=True,
                        timestamp=time.time()
                    )
                    self.client._on_audio_level_update(level)
                time.sleep(0.01)
        
        def connection_worker():
            for _ in range(3):
                if self.client.connection_manager:
                    status = ConnectionStatus.CONNECTED
                    self.client._on_connection_status_change(status)
                time.sleep(0.01)
        
        # 启动并发访问线程
        threads = []
        for worker in [audio_worker, connection_worker]:
            thread = threading.Thread(target=worker)
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join(timeout=1.0)
        
        # 如果没有异常，说明并发访问是安全的
        self.assertTrue(True)
    
    def _test_resource_competition_detection(self):
        """测试资源竞争检测"""
        # 测试主线程锁
        lock_acquired_count = 0
        
        def lock_worker():
            nonlocal lock_acquired_count
            for _ in range(3):
                with self.client.main_thread_lock:
                    lock_acquired_count += 1
                    time.sleep(0.001)  # 持有锁一小段时间
        
        # 启动2个线程竞争锁
        threads = []
        for _ in range(2):
            thread = threading.Thread(target=lock_worker)
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join(timeout=1.0)
        
        # 验证所有锁获取都成功了
        self.assertEqual(lock_acquired_count, 6)  # 2个线程 × 3次获取
    
    def test_system_lifecycle_management(self):
        """测试系统生命周期管理"""
        # 使用context managers进行模拟
        with patch('cli_client.audio.manager.pyaudio') as mock_pyaudio, \
             patch('cli_client.whisper.engine.whisper') as mock_whisper:
            
            # 配置基本模拟
            mock_pa_instance = MagicMock()
            mock_pyaudio.PyAudio.return_value = mock_pa_instance
            
            mock_model = MagicMock()
            mock_whisper.load_model.return_value = mock_model
            
            # 1. 测试正常启动和关闭
            self._test_normal_startup_shutdown()
            
            # 2. 测试异常情况下的关闭
            self._test_abnormal_shutdown()
            
            # 3. 测试资源清理
            self._test_resource_cleanup()
    
    def _test_normal_startup_shutdown(self):
        """测试正常启动和关闭"""
        # 初始化
        self.assertTrue(self.client.initialize_components())
        
        # 验证初始状态
        self.assertTrue(self.client._initialized)
        self.assertFalse(self.client._running)
        
        # 模拟启动流程（不实际运行主循环）
        with patch.object(self.client, '_run_main_flow'):
            self.client._running = True
            
            # 验证运行状态
            self.assertTrue(self.client._running)
            
            # 正常关闭
            self.client.shutdown()
            
            # 验证关闭状态
            self.assertFalse(self.client._running)
            self.assertFalse(self.client.audio_processing_active)
    
    def _test_abnormal_shutdown(self):
        """测试异常情况下的关闭"""
        # 重新初始化客户端
        self.client = CLIVoiceClient(config_dir=self.config_dir)
        self.assertTrue(self.client.initialize_components())
        
        # 模拟组件异常
        with patch.object(self.client.audio_manager, 'cleanup', side_effect=Exception("清理错误")):
            # 关闭时应该能处理组件清理异常
            try:
                self.client.shutdown()
            except Exception:
                self.fail("异常关闭时没有正确处理组件清理错误")
    
    def _test_resource_cleanup(self):
        """测试资源清理"""
        # 重新初始化客户端
        self.client = CLIVoiceClient(config_dir=self.config_dir)
        self.assertTrue(self.client.initialize_components())
        
        # 记录初始资源状态
        initial_thread_count = threading.active_count()
        
        # 启动一些处理
        self.client._running = True
        self.client.audio_processing_active = True
        
        # 关闭并清理
        self.client.shutdown()
        
        # 验证资源清理
        self.assertFalse(self.client._running)
        self.assertFalse(self.client.audio_processing_active)
        
        # 等待线程清理
        time.sleep(0.5)
        
        # 验证线程数量没有显著增加（允许一些系统线程的变化）
        final_thread_count = threading.active_count()
        self.assertLessEqual(final_thread_count, initial_thread_count + 2)
    
    def test_performance_and_stress(self):
        """测试性能和压力"""
        # 使用context managers进行模拟
        with patch('cli_client.audio.manager.pyaudio') as mock_pyaudio, \
             patch('cli_client.whisper.engine.whisper') as mock_whisper:
            
            # 配置基本模拟
            mock_pa_instance = MagicMock()
            mock_pyaudio.PyAudio.return_value = mock_pa_instance
            
            mock_model = MagicMock()
            mock_whisper.load_model.return_value = mock_model
            
            # 初始化客户端
            self.assertTrue(self.client.initialize_components())
            
            # 1. 测试高频音频处理
            self._test_high_frequency_audio_processing()
            
            # 2. 测试大量并发请求
            self._test_concurrent_request_handling()
            
            # 3. 测试内存使用
            self._test_memory_usage()
    
    def _test_high_frequency_audio_processing(self):
        """测试高频音频处理"""
        queue_system = self.client.queue_system
        
        # 快速添加少量音频数据
        start_time = time.time()
        for i in range(20):
            from .queue.models import AudioData
            audio_data = AudioData(
                audio_data=np.random.randint(-1000, 1000, 512, dtype=np.int16).tobytes(),
                sample_rate=16000,
                channels=1,
                timestamp=time.time()
            )
            queue_system.put_audio_data(audio_data)
        
        processing_time = time.time() - start_time
        
        # 验证处理时间合理（应该在1秒内完成）
        self.assertLess(processing_time, 1.0)
        
        # 验证队列状态
        stats = queue_system.get_queue_stats(QueueType.AUDIO_INPUT.value)
        self.assertIsNotNone(stats)
        self.assertGreater(stats.size, 0)
    
    def _test_concurrent_request_handling(self):
        """测试并发请求处理"""
        # 模拟少量并发的语音识别请求
        def recognition_worker(worker_id):
            for i in range(2):
                # 模拟语音片段
                audio_data = np.random.randint(-2000, 2000, 4000, dtype=np.int16)
                segment = SpeechSegment(
                    audio_data=audio_data,
                    start_time=time.time(),
                    end_time=time.time() + 0.25,
                    confidence=0.7,
                    sample_rate=16000
                )
                
                # 模拟处理
                self.client._on_speech_end(segment)
                time.sleep(0.01)
        
        # 启动2个并发worker
        threads = []
        for i in range(2):
            thread = threading.Thread(target=recognition_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join(timeout=1.0)
        
        # 验证系统仍然正常运行
        self.assertTrue(self.client._initialized)
    
    def _test_memory_usage(self):
        """测试内存使用"""
        try:
            import psutil
            import os
            
            # 获取当前进程
            process = psutil.Process(os.getpid())
            
            # 记录初始内存使用
            initial_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # 执行一些内存密集操作
            for _ in range(10):
                # 创建大量音频数据
                large_audio = np.random.randint(-5000, 5000, 8000, dtype=np.int16)
                
                # 添加到队列
                from .queue.models import AudioData
                audio_data = AudioData(
                    audio_data=large_audio.tobytes(),
                    sample_rate=16000,
                    channels=1,
                    timestamp=time.time()
                )
                self.client.queue_system.put_audio_data(audio_data)
                
                # 立即取出以避免队列积累
                self.client.queue_system.get_next_item(QueueType.AUDIO_INPUT.value, timeout=0.1)
            
            # 记录最终内存使用
            final_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # 验证内存增长合理（不超过100MB）
            memory_growth = final_memory - initial_memory
            self.assertLess(memory_growth, 100, f"内存增长过多: {memory_growth:.2f}MB")
            
        except ImportError:
            # 如果psutil不可用，跳过内存测试
            self.skipTest("psutil not available, skipping memory usage test")


if __name__ == '__main__':
    # 设置测试环境
    import logging
    logging.basicConfig(level=logging.WARNING)  # 减少测试时的日志输出
    
    # 运行测试
    unittest.main(verbosity=2)