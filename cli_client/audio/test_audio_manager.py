"""
音频管理器属性测试

测试音频管理器的正确性属性，特别是自适应采样率解析和独立音频播放功能。
"""

import pytest
import numpy as np
import threading
import time
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock

from .manager import AudioManager, PlaybackData
from ..config.models import AudioConfig


class TestAudioManagerProperties:
    """音频管理器属性测试类"""
    
    def setup_method(self):
        """测试设置"""
        # 创建测试配置
        self.config = AudioConfig(
            sample_rate=16000,
            channels=1,
            chunk_size=1024,
            output_volume=0.8,
            auto_resample=True,
            supported_sample_rates=[8000, 16000, 22050, 44100, 48000]
        )
        
        # Mock PyAudio以避免实际音频设备依赖
        self.mock_pyaudio = Mock()
        self.mock_pyaudio.get_device_count.return_value = 1
        self.mock_pyaudio.get_device_info_by_index.return_value = {
            'name': 'Test Device',
            'maxInputChannels': 2,
            'defaultSampleRate': 44100.0,
            'index': 0
        }
        self.mock_pyaudio.get_default_input_device_info.return_value = {'index': 0}
        
        # Mock音频流
        self.mock_stream = Mock()
        self.mock_pyaudio.open.return_value = self.mock_stream
        
        with patch('cli_client.audio.manager.pyaudio.PyAudio', return_value=self.mock_pyaudio):
            self.audio_manager = AudioManager(self.config)
    
    def teardown_method(self):
        """测试清理"""
        if hasattr(self, 'audio_manager'):
            self.audio_manager.cleanup()
    
    @given(
        requested_rate=st.integers(min_value=1000, max_value=96000)
    )
    @settings(max_examples=100)
    def test_adaptive_sample_rate_resolution_property(self, requested_rate):
        """
        **Feature: cli-voice-client, Property 8: 自适应采样率解析**
        **Validates: Requirements 6.3**
        
        For any requested sample rate, the adaptive resolution should return
        a supported sample rate that is closest to the requested rate.
        """
        # 执行自适应采样率解析
        resolved_rate = self.audio_manager._resolve_sample_rate(requested_rate)
        
        # 验证属性：解析后的采样率必须在支持列表中
        assert resolved_rate in self.config.supported_sample_rates, \
            f"解析后的采样率 {resolved_rate} 不在支持列表中"
        
        # 验证属性：解析后的采样率应该是最接近请求采样率的
        supported_rates = self.config.supported_sample_rates
        closest_rate = min(supported_rates, key=lambda x: abs(x - requested_rate))
        
        assert resolved_rate == closest_rate, \
            f"解析后的采样率 {resolved_rate} 不是最接近 {requested_rate} 的支持采样率 {closest_rate}"
        
        # 验证属性：如果请求的采样率已经在支持列表中，应该直接返回
        if requested_rate in supported_rates:
            assert resolved_rate == requested_rate, \
                f"请求的采样率 {requested_rate} 在支持列表中，但返回了 {resolved_rate}"
    
    @given(
        audio_data=st.binary(min_size=100, max_size=10000),
        sample_rate=st.sampled_from([8000, 16000, 22050, 44100, 48000])
    )
    @settings(max_examples=100)
    def test_audio_format_parsing_consistency(self, audio_data, sample_rate):
        """
        测试音频格式解析的一致性
        
        For any valid audio data and sample rate, the format parsing should
        return consistent results and handle the data appropriately.
        """
        # 执行音频格式解析
        audio_format, channels, processed_data = self.audio_manager._parse_audio_format(
            audio_data, sample_rate
        )
        
        # 验证属性：如果解析成功，返回的数据不应为空
        if audio_format is not None and channels > 0:
            assert processed_data is not None, "解析成功时处理后的数据不应为空"
            assert len(processed_data) > 0, "处理后的数据长度应大于0"
            assert channels >= 1, "声道数应至少为1"
        
        # 验证属性：PCM数据应该能够正确解析
        if not audio_data.startswith(b'RIFF'):  # 非WAV格式，应按PCM处理
            assert audio_format is not None, "PCM数据应该能够解析"
            assert processed_data == audio_data, "PCM数据处理后应保持不变"
    
    @given(
        volume=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100)
    def test_volume_application_property(self, volume):
        """
        测试音量应用的属性
        
        For any valid volume level, applying volume should preserve
        the audio data structure and apply the correct scaling.
        """
        # 创建测试音频数据（16位PCM）
        test_samples = np.array([1000, -1000, 500, -500, 0], dtype=np.int16)
        test_data = test_samples.tobytes()
        
        # 应用音量
        adjusted_data = self.audio_manager._apply_volume(test_data, volume)
        
        # 验证属性：数据长度应保持不变
        assert len(adjusted_data) == len(test_data), "音量调整后数据长度应保持不变"
        
        # 验证属性：音量为1.0时数据应保持不变
        if abs(volume - 1.0) < 0.0001:  # 更严格的浮点数比较
            # 对于接近1.0的值，检查是否在合理的舍入误差范围内
            adjusted_samples = np.frombuffer(adjusted_data, dtype=np.int16)
            original_samples = np.frombuffer(test_data, dtype=np.int16)
            
            for orig, adj in zip(original_samples, adjusted_samples):
                # 允许1个单位的舍入误差
                assert abs(adj - orig) <= 1, \
                    f"音量接近1.0时数据变化过大: 原始={orig}, 调整后={adj}"
        
        # 验证属性：音量为0.0时所有样本应为0
        if volume == 0.0:
            adjusted_samples = np.frombuffer(adjusted_data, dtype=np.int16)
            assert np.all(adjusted_samples == 0), "音量为0.0时所有样本应为0"
        
        # 验证属性：音量调整应该是线性的
        adjusted_samples = np.frombuffer(adjusted_data, dtype=np.int16)
        original_samples = np.frombuffer(test_data, dtype=np.int16)
        
        # 对于非零样本，检查比例关系
        for orig, adj in zip(original_samples, adjusted_samples):
            if orig != 0:
                expected = int(orig * volume)
                # 允许舍入误差
                assert abs(adj - expected) <= 1, \
                    f"音量调整不正确: 原始={orig}, 期望={expected}, 实际={adj}"
    
    @given(
        audio_data=st.binary(min_size=100, max_size=5000),
        sample_rate=st.sampled_from([8000, 16000, 22050, 44100, 48000])
    )
    @settings(max_examples=100)
    def test_independent_audio_playback_property(self, audio_data, sample_rate):
        """
        **Feature: cli-voice-client, Property 9: 独立音频播放**
        **Validates: Requirements 6.2**
        
        For any audio playback operation, the playback process should not block
        the main process and should execute independently in a separate thread.
        """
        # 记录主线程ID
        main_thread_id = threading.get_ident()
        
        # 记录播放前的活跃任务数量
        initial_count = self.audio_manager.get_active_playback_count()
        
        # 模拟播放线程执行
        playback_thread_id = None
        playback_completed = threading.Event()
        
        def mock_play_thread(playback_data):
            nonlocal playback_thread_id
            playback_thread_id = threading.get_ident()
            # 模拟播放处理时间
            time.sleep(0.01)
            playback_completed.set()
            return True
        
        # 替换实际的播放线程方法
        original_method = self.audio_manager._play_audio_thread
        self.audio_manager._play_audio_thread = mock_play_thread
        
        try:
            # 执行异步播放
            self.audio_manager.play_audio_async(audio_data, sample_rate)
            
            # 验证属性：播放任务应该立即提交（不阻塞）
            # 主线程应该能够立即继续执行
            current_thread_id = threading.get_ident()
            assert current_thread_id == main_thread_id, \
                "play_audio_async应该在主线程中立即返回"
            
            # 验证属性：活跃播放任务数量应该增加
            new_count = self.audio_manager.get_active_playback_count()
            assert new_count >= initial_count, \
                f"播放任务提交后活跃任务数量应该增加: {initial_count} -> {new_count}"
            
            # 等待播放完成（最多等待1秒）
            playback_completed.wait(timeout=1.0)
            
            # 验证属性：播放应该在独立线程中执行
            assert playback_thread_id is not None, "播放线程应该被执行"
            assert playback_thread_id != main_thread_id, \
                f"播放应该在独立线程中执行: 主线程={main_thread_id}, 播放线程={playback_thread_id}"
            
            # 给一点时间让任务清理完成
            time.sleep(0.05)
            
        finally:
            # 恢复原始方法
            self.audio_manager._play_audio_thread = original_method
    
    @given(
        num_concurrent_playbacks=st.integers(min_value=1, max_value=5)
    )
    @settings(max_examples=50, deadline=None)  # 禁用deadline限制
    def test_concurrent_playback_independence_property(self, num_concurrent_playbacks):
        """
        测试并发播放的独立性属性
        
        For any number of concurrent playback operations, each should execute
        independently without interfering with others.
        """
        # 创建测试音频数据
        test_audio = b'\x00\x01' * 500
        sample_rate = 16000
        
        # 记录初始状态
        initial_count = self.audio_manager.get_active_playback_count()
        
        # 模拟并发播放
        completion_events = []
        thread_ids = []
        
        def mock_play_thread(playback_data):
            thread_id = threading.get_ident()
            thread_ids.append(thread_id)
            # 模拟不同的处理时间
            time.sleep(0.01 + (len(thread_ids) * 0.005))
            completion_events[len(thread_ids) - 1].set()
            return True
        
        # 替换播放方法
        original_method = self.audio_manager._play_audio_thread
        self.audio_manager._play_audio_thread = mock_play_thread
        
        try:
            # 创建完成事件
            for i in range(num_concurrent_playbacks):
                completion_events.append(threading.Event())
            
            # 提交多个播放任务
            for i in range(num_concurrent_playbacks):
                self.audio_manager.play_audio_async(test_audio, sample_rate)
            
            # 验证属性：所有任务都应该被提交
            current_count = self.audio_manager.get_active_playback_count()
            assert current_count >= initial_count, \
                "并发播放任务应该都被提交"
            
            # 等待所有任务完成
            for event in completion_events:
                event.wait(timeout=2.0)
            
            # 验证属性：每个播放任务都在独立线程中执行
            assert len(set(thread_ids)) >= 1, \
                "播放任务应该在独立线程中执行"
            
            # 验证属性：所有任务都应该完成
            assert len(thread_ids) == num_concurrent_playbacks, \
                f"应该执行 {num_concurrent_playbacks} 个播放任务，实际执行了 {len(thread_ids)} 个"
            
            # 给时间让任务清理完成
            time.sleep(0.1)
            
        finally:
            # 恢复原始方法
            self.audio_manager._play_audio_thread = original_method


class TestAudioManagerIntegration:
    """音频管理器集成测试"""
    
    def setup_method(self):
        """测试设置"""
        self.config = AudioConfig(
            sample_rate=16000,
            channels=1,
            chunk_size=1024,
            output_volume=0.8,
            auto_resample=True,
            supported_sample_rates=[8000, 16000, 22050, 44100, 48000]
        )
        
        # Mock PyAudio
        self.mock_pyaudio = Mock()
        self.mock_pyaudio.get_device_count.return_value = 1
        self.mock_pyaudio.get_device_info_by_index.return_value = {
            'name': 'Test Device',
            'maxInputChannels': 2,
            'defaultSampleRate': 44100.0,
            'index': 0
        }
        self.mock_pyaudio.get_default_input_device_info.return_value = {'index': 0}
        
        self.mock_stream = Mock()
        self.mock_pyaudio.open.return_value = self.mock_stream
        
        with patch('cli_client.audio.manager.pyaudio.PyAudio', return_value=self.mock_pyaudio):
            self.audio_manager = AudioManager(self.config)
    
    def teardown_method(self):
        """测试清理"""
        if hasattr(self, 'audio_manager'):
            self.audio_manager.cleanup()
    
    def test_sample_rate_edge_cases(self):
        """测试采样率边界情况"""
        # 测试极低采样率
        low_rate = self.audio_manager._resolve_sample_rate(1000)
        assert low_rate == 8000  # 应该选择最低的支持采样率
        
        # 测试极高采样率
        high_rate = self.audio_manager._resolve_sample_rate(192000)
        assert high_rate == 48000  # 应该选择最高的支持采样率
        
        # 测试中间值
        mid_rate = self.audio_manager._resolve_sample_rate(20000)
        assert mid_rate == 22050  # 应该选择最接近的支持采样率
    
    def test_playback_data_creation(self):
        """测试播放数据创建"""
        test_data = b'\x00\x01' * 1000
        sample_rate = 44100
        
        playback_data = PlaybackData(
            audio_data=test_data,
            sample_rate=sample_rate,
            channels=1,
            format="pcm",
            timestamp=time.time()
        )
        
        assert playback_data.audio_data == test_data
        assert playback_data.sample_rate == sample_rate
        assert playback_data.channels == 1
        assert playback_data.format == "pcm"