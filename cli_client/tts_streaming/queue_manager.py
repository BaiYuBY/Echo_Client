"""
TTS流式播放队列管理器

实现基于序列ID的TTS片段队列管理和顺序播放系统。
"""

import base64
import threading
import time
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, Future

from ..utils.logging import get_logger


@dataclass
class TTSSegment:
    """TTS片段数据"""
    sequence_id: int
    text: str
    audio_data: bytes
    sample_rate: int
    timestamp: float
    worker_id: str = "unknown"


@dataclass
class TTSSessionInfo:
    """TTS会话信息"""
    session_id: str
    total_segments: int
    current_segment: int
    is_final_segment: bool


class PlaybackState(Enum):
    """播放状态"""
    IDLE = "idle"
    CACHING = "caching"      # 缓存阶段 (total_segments = 0)
    DETECTING = "detecting"  # 检测阶段 (total_segments > 0)
    PLAYING = "playing"
    STOPPED = "stopped"
    ERROR = "error"


class TTSQueueManager:
    """
    TTS流式播放队列管理器
    
    负责维护TTS片段队列，按序列ID顺序播放，支持紧急停止和队列清理。
    """
    
    def __init__(self, audio_callback: Callable[[bytes, int], None], 
                 text_callback: Callable[[str], None],
                 tts_config: Optional['TTSConfig'] = None,
                 session_completed_callback: Optional[Callable[[str], None]] = None):
        """
        初始化TTS队列管理器
        
        Args:
            audio_callback: 音频播放回调函数 (audio_data, sample_rate)
            text_callback: 文本显示回调函数 (text)
            tts_config: TTS配置（可选）
            session_completed_callback: 会话完成回调函数 (session_id)
        """
        self.logger = get_logger(__name__)
        
        # 回调函数
        self.audio_callback = audio_callback
        self.text_callback = text_callback
        self.session_completed_callback = session_completed_callback
        
        # TTS配置
        if tts_config is None:
            # 使用默认配置
            from ..config.models import TTSConfig
            tts_config = TTSConfig()
        self.tts_config = tts_config
        
        # 队列管理
        self.segment_queue: Dict[str, Dict[int, TTSSegment]] = {}  # session_id -> {sequence_id -> segment}
        self.session_info: Dict[str, TTSSessionInfo] = {}  # session_id -> session_info
        self.next_expected_id: Dict[str, int] = {}  # session_id -> next_sequence_id
        self.expected_segments: Dict[str, int] = {}  # session_id -> expected_segments (两阶段检测)
        self.session_state: Dict[str, PlaybackState] = {}  # session_id -> state (两阶段状态)
        
        # 播放状态
        self.playback_state = PlaybackState.IDLE
        self.current_session_id: Optional[str] = None
        self.current_playback_future: Optional[Future] = None
        
        # 线程安全
        self.queue_lock = threading.RLock()
        self.playback_lock = threading.Lock()
        
        # 播放线程池 - 使用daemon线程避免挂起
        self.playback_executor = ThreadPoolExecutor(
            max_workers=1, 
            thread_name_prefix="TTSPlayback"
        )
        
        # 统计信息
        self.stats = {
            "segments_received": 0,
            "segments_played": 0,
            "sessions_completed": 0,
            "emergency_stops": 0,
            "playback_errors": 0,
            "duplicate_segments": 0,
            "phase_transitions": 0,  # 从缓存阶段到检测阶段的转换次数
            "timeout_events": 0  # 超时事件次数
        }
        
        self.logger.info(f"TTS队列管理器初始化完成 (立即播放模式: {self.tts_config.immediate_start}, "
                        f"超时: {self.tts_config.segment_wait_timeout}秒)")
    
    def add_segment(self, session_id: str, segment_data: Dict[str, Any], 
                   session_info_data: Dict[str, Any]) -> bool:
        """
        添加TTS片段到队列（实现两阶段检测机制）
        
        Args:
            session_id: 会话ID
            segment_data: 片段数据
            session_info_data: 会话信息数据
            
        Returns:
            是否添加成功
        """
        try:
            with self.queue_lock:
                # 解析片段数据
                sequence_id = segment_data.get("sequence_id", 0)
                text = segment_data.get("text", "")
                audio_data_b64 = segment_data.get("audio_data", "")
                sample_rate = segment_data.get("sample_rate", 22050)
                timestamp = segment_data.get("timestamp", time.time())
                worker_id = segment_data.get("worker_id", "unknown")
                
                # 解析会话信息
                total_segments = session_info_data.get("total_segments", 0)
                current_segment = session_info_data.get("current_segment", 1)
                is_final_segment = session_info_data.get("is_final_segment", False)
                
                # 初始化会话队列
                if session_id not in self.segment_queue:
                    self.segment_queue[session_id] = {}
                    self.next_expected_id[session_id] = 1  # 从1开始
                    self.expected_segments[session_id] = 0  # 初始为0（缓存阶段）
                    self.session_state[session_id] = PlaybackState.CACHING  # 初始状态：缓存阶段
                    self.logger.info(f"🆕 初始化新会话: {session_id}, 状态=CACHING")
                
                # 检查重复片段
                if sequence_id in self.segment_queue[session_id]:
                    self.logger.warning(f"⚠️ 重复片段: 会话={session_id}, 序列={sequence_id}, 忽略")
                    self.stats["duplicate_segments"] += 1
                    return False
                
                # 解码音频数据
                try:
                    audio_data = base64.b64decode(audio_data_b64)
                except Exception as e:
                    self.logger.error(f"音频数据解码失败: {e}")
                    return False
                
                # 创建片段对象
                segment = TTSSegment(
                    sequence_id=sequence_id,
                    text=text,
                    audio_data=audio_data,
                    sample_rate=sample_rate,
                    timestamp=timestamp,
                    worker_id=worker_id
                )
                
                # 创建会话信息
                session_info = TTSSessionInfo(
                    session_id=session_id,
                    total_segments=total_segments,
                    current_segment=current_segment,
                    is_final_segment=is_final_segment
                )
                
                # 添加片段到队列
                self.segment_queue[session_id][sequence_id] = segment
                self.session_info[session_id] = session_info
                
                self.stats["segments_received"] += 1
                
                # 获取当前状态
                current_state = self.session_state.get(session_id, PlaybackState.CACHING)
                received_count = len(self.segment_queue[session_id])
                
                self.logger.info(f"📥 TTS片段已添加: 会话={session_id}, 序列={sequence_id}/{total_segments}, "
                               f"已接收={received_count}, 状态={current_state.value}, "
                               f"文本='{text[:30]}...'")
                
                # ========== 方案C: 立即播放模式 ==========
                
                # 1. 如果启用立即播放且收到第一个片段，立即开始播放
                if self.tts_config.immediate_start and sequence_id == 1:
                    if not self._is_playback_running(session_id):
                        self.logger.info(f"🎬 [立即播放] 收到第一个片段，启动播放: {session_id}")
                        self._try_start_playback(session_id)
                
                # 2. 当收到 total_segments > 0 时，设置预期片段数
                if total_segments > 0 and self.expected_segments[session_id] == 0:
                    self.expected_segments[session_id] = total_segments
                    self.session_state[session_id] = PlaybackState.DETECTING
                    self.stats["phase_transitions"] += 1
                    self.logger.info(f"🔄 [设置预期] 会话={session_id}: 预期片段数={total_segments}")
                    
                    # 如果播放已经在运行，不需要额外操作
                    # 播放循环会自动检测到 expected_segments 并在播放完成后停止
                
                return True
                
        except Exception as e:
            self.logger.error(f"添加TTS片段失败: {e}")
            return False
    
    def _is_playback_running(self, session_id: str) -> bool:
        """
        检查指定会话是否正在播放
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否正在播放
        """
        with self.playback_lock:
            return (self.playback_state == PlaybackState.PLAYING and 
                    self.current_session_id == session_id)
    
    def _try_start_playback(self, session_id: str) -> None:
        """
        尝试开始播放（如果当前空闲且有可播放的片段）
        
        Args:
            session_id: 会话ID
        """
        with self.playback_lock:
            # 如果当前正在播放，不启动新的播放
            if self.playback_state == PlaybackState.PLAYING:
                return
            
            # 检查是否有可播放的片段
            if self._has_next_segment(session_id):
                self.current_session_id = session_id
                self.playback_state = PlaybackState.PLAYING
                
                # 提交播放任务
                self.current_playback_future = self.playback_executor.submit(
                    self._playback_loop, session_id
                )
                
                self.logger.info(f"开始TTS播放循环: {session_id}")
    
    def _has_next_segment(self, session_id: str) -> bool:
        """
        检查是否有下一个可播放的片段
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否有下一个片段
        """
        with self.queue_lock:
            if session_id not in self.segment_queue:
                return False
            
            next_id = self.next_expected_id.get(session_id, 1)
            return next_id in self.segment_queue[session_id]
    
    def _playback_loop(self, session_id: str) -> None:
        """
        播放循环主逻辑（支持两阶段检测）
        
        Args:
            session_id: 会话ID
        """
        try:
            self.logger.info(f"🎵 TTS播放循环开始: {session_id}")
            
            loop_start_time = time.time()
            max_loop_duration = self.tts_config.max_playback_duration  # 使用配置的最大播放时长
            
            while True:
                # 检查循环时间，防止无限循环
                if time.time() - loop_start_time > max_loop_duration:
                    self.logger.warning(f"⏱️ 播放循环超时，强制退出: {session_id}")
                    break
                
                # 检查是否被停止
                if self.playback_state == PlaybackState.STOPPED:
                    self.logger.info("⏹️ 播放被停止")
                    break
                
                # 获取下一个片段
                segment = self._get_next_segment(session_id)
                if not segment:
                    # 检查会话是否完成
                    if self._is_session_complete(session_id):
                        self.logger.info(f"🎉 会话播放完成: {session_id}")
                        self._complete_session(session_id)
                        break
                    else:
                        # 检查当前状态
                        current_state = self.session_state.get(session_id, PlaybackState.CACHING)
                        expected = self.expected_segments.get(session_id, 0)
                        received = len(self.segment_queue.get(session_id, {}))
                        next_expected = self.next_expected_id.get(session_id, 1)
                        
                        if current_state == PlaybackState.CACHING:
                            # 缓存阶段：等待更多片段或阶段转换
                            self.logger.info(f"📦 [缓存阶段等待] 会话={session_id}, 已接收={received}, "
                                           f"等待片段={next_expected}")
                        else:
                            # 检测阶段：等待缺失片段
                            self.logger.info(f"⏳ [检测阶段等待] 会话={session_id}, 期望序列={next_expected}, "
                                           f"已接收={received}/{expected}")
                        
                        # 等待更多片段
                        wait_count = 0
                        # 使用配置的超时时间
                        max_wait_cycles = int(self.tts_config.segment_wait_timeout * 10)  # 每次等待0.1秒
                        
                        while wait_count < max_wait_cycles and not self._get_next_segment(session_id):
                            if self.playback_state == PlaybackState.STOPPED:
                                break
                            time.sleep(0.1)
                            wait_count += 1
                            
                            # 每5秒记录一次等待状态
                            if wait_count % 50 == 0:
                                elapsed = wait_count * 0.1
                                expected = self.expected_segments.get(session_id, 0)
                                received = len(self.segment_queue.get(session_id, {}))
                                
                                self.logger.info(f"⏳ [等待中] 已等待 {elapsed:.1f}秒, 片段 {next_expected}, "
                                               f"进度={received}/{expected if expected > 0 else '?'}")
                        
                        # 如果等待超时且仍无片段
                        if wait_count >= max_wait_cycles:
                            self.stats["timeout_events"] += 1
                            self.logger.warning(f"⏱️ [超时] 等待片段 {next_expected} 超时 "
                                              f"({self.tts_config.segment_wait_timeout}秒)")
                            
                            # 调用超时处理接口
                            self._on_segment_timeout(session_id, next_expected)
                            
                            # 检查是否设置了预期片段数
                            if self.expected_segments.get(session_id, 0) == 0:
                                # 如果还没有预期值，使用已接收的片段数
                                received = len(self.segment_queue.get(session_id, {}))
                                self.logger.warning(f"⚠️ [超时保护] 会话={session_id}, "
                                                  f"使用已接收片段数={received}作为预期值")
                                self.expected_segments[session_id] = received
                                self.session_state[session_id] = PlaybackState.DETECTING
                                self.stats["phase_transitions"] += 1
                                # 继续尝试播放
                                continue
                            else:
                                # 已有预期值，退出循环
                                self.logger.warning(f"⏱️ 等待片段超时，退出播放循环: {session_id}")
                                break
                        
                        continue
                
                # 播放片段
                success = self._play_segment(segment)
                if not success:
                    self.logger.error(f"❌ 片段播放失败: {segment.sequence_id}")
                    self.stats["playback_errors"] += 1
                    # 继续播放下一个片段，不中断
                
                # 更新下一个期望的ID
                with self.queue_lock:
                    self.next_expected_id[session_id] = segment.sequence_id + 1
                
                self.stats["segments_played"] += 1
                
                # 检查是否为最后一个片段（基于expected_segments）
                expected = self.expected_segments.get(session_id, 0)
                if expected > 0 and segment.sequence_id >= expected:
                    self.logger.info(f"🎬 播放最后片段完成: {session_id}, 序列={segment.sequence_id}/{expected}")
                    self._complete_session(session_id)
                    break
            
        except Exception as e:
            self.logger.error(f"❌ 播放循环异常: {e}")
            self.playback_state = PlaybackState.ERROR
            self.stats["playback_errors"] += 1
        
        finally:
            # 清理播放状态
            with self.playback_lock:
                if self.current_session_id == session_id:
                    self.current_session_id = None
                    self.playback_state = PlaybackState.IDLE
                    self.current_playback_future = None
            
            self.logger.info(f"🔚 TTS播放循环结束: {session_id}")
    
    def _get_next_segment(self, session_id: str) -> Optional[TTSSegment]:
        """
        获取下一个要播放的片段
        
        Args:
            session_id: 会话ID
            
        Returns:
            下一个片段，如果没有则返回None
        """
        with self.queue_lock:
            if session_id not in self.segment_queue:
                return None
            
            next_id = self.next_expected_id.get(session_id, 1)
            return self.segment_queue[session_id].get(next_id)
    
    def _is_session_complete(self, session_id: str) -> bool:
        """
        检查会话是否完成（两阶段检测机制）
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话是否完成
        """
        with self.queue_lock:
            # 检查会话是否存在
            if session_id not in self.segment_queue:
                return False
            
            # 获取预期片段数
            expected = self.expected_segments.get(session_id, 0)
            
            # 如果还在缓存阶段（expected = 0），未完成
            if expected == 0:
                return False
            
            # 检测阶段：比较已接收数量和预期数量
            received = len(self.segment_queue[session_id])
            next_id = self.next_expected_id.get(session_id, 1)
            
            # 完成条件：已播放到最后一个片段
            is_complete = next_id > expected
            
            if is_complete:
                self.logger.info(f"✅ [会话完成] 会话={session_id}: 已播放={next_id-1}, 预期={expected}")
            
            return is_complete
    
    def _play_segment(self, segment: TTSSegment) -> bool:
        """
        播放单个片段
        
        Args:
            segment: 要播放的片段
            
        Returns:
            是否播放成功
        """
        try:
            # 显示文本
            if self.text_callback:
                try:
                    self.text_callback(segment.text)
                except Exception as e:
                    self.logger.error(f"文本显示回调失败: {e}")
            
            # 播放音频
            if self.audio_callback and segment.audio_data:
                try:
                    self.audio_callback(segment.audio_data, segment.sample_rate)
                    self.logger.debug(f"播放片段 {segment.sequence_id}: '{segment.text[:30]}...'")
                except Exception as e:
                    self.logger.error(f"音频播放回调失败: {e}")
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"播放片段失败: {e}")
            return False
    
    def _on_segment_timeout(self, session_id: str, expected_sequence_id: int) -> None:
        """
        片段等待超时处理接口
        
        当等待某个片段超时时调用此方法。
        子类或用户可以重写此方法来实现自定义的超时处理逻辑。
        
        Args:
            session_id: 会话ID
            expected_sequence_id: 期望的片段序列号
            
        示例用途:
            - 记录超时事件到日志
            - 发送通知给用户
            - 尝试重新请求缺失的片段
            - 播放提示音或静音填充
            - 更新UI显示超时状态
        """
        # 默认实现：只记录日志
        self.logger.warning(f"⏱️ [TIMEOUT_HANDLER] 会话={session_id}, "
                          f"片段={expected_sequence_id} 等待超时")
        
        # TODO: 在这里添加自定义的超时处理逻辑
        # 例如:
        # - self._play_silence_placeholder()  # 播放静音占位
        # - self._notify_user_timeout()  # 通知用户
        # - self._request_missing_segment(session_id, expected_sequence_id)  # 重新请求
    
    def _complete_session(self, session_id: str) -> None:
        """
        完成会话处理（清理两阶段状态）
        
        Args:
            session_id: 会话ID
        """
        with self.queue_lock:
            # 清理会话数据
            if session_id in self.segment_queue:
                segment_count = len(self.segment_queue[session_id])
                del self.segment_queue[session_id]
                self.logger.debug(f"清理片段队列: {segment_count}个片段")
            
            if session_id in self.session_info:
                del self.session_info[session_id]
            
            if session_id in self.next_expected_id:
                del self.next_expected_id[session_id]
            
            # 清理两阶段状态
            if session_id in self.expected_segments:
                expected = self.expected_segments[session_id]
                del self.expected_segments[session_id]
                self.logger.debug(f"清理预期片段数: {expected}")
            
            if session_id in self.session_state:
                state = self.session_state[session_id]
                del self.session_state[session_id]
                self.logger.debug(f"清理会话状态: {state.value}")
            
            self.stats["sessions_completed"] += 1
            
            self.logger.info(f"✅ 会话清理完成: {session_id}")
        
        # 调用会话完成回调（在锁外调用，避免阻塞）
        if self.session_completed_callback:
            try:
                # 使用线程异步调用，确保不阻塞
                threading.Thread(
                    target=self.session_completed_callback,
                    args=(session_id,),
                    daemon=True,
                    name=f"SessionCompletedCallback-{session_id[:8]}"
                ).start()
            except Exception as e:
                self.logger.error(f"调用会话完成回调失败: {e}")
    
    def emergency_stop(self) -> bool:
        """
        紧急停止当前播放并清除所有队列（包括两阶段状态）
        
        Returns:
            是否停止成功
        """
        try:
            self.logger.info("🛑 执行紧急停止")
            
            with self.playback_lock:
                # 设置停止状态
                self.playback_state = PlaybackState.STOPPED
                
                # 取消当前播放任务
                if self.current_playback_future:
                    self.current_playback_future.cancel()
                    self.current_playback_future = None
                
                self.current_session_id = None
            
            # 清除所有队列数据和两阶段状态
            with self.queue_lock:
                self.segment_queue.clear()
                self.session_info.clear()
                self.next_expected_id.clear()
                self.expected_segments.clear()  # 清理两阶段状态
                self.session_state.clear()  # 清理两阶段状态
            
            # 重置状态为空闲
            with self.playback_lock:
                self.playback_state = PlaybackState.IDLE
            
            self.stats["emergency_stops"] += 1
            
            self.logger.info("✅ 紧急停止完成")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ 紧急停止失败: {e}")
            return False
    
    def get_queue_status(self) -> Dict[str, Any]:
        """
        获取队列状态信息（包括两阶段状态）
        
        Returns:
            队列状态字典
        """
        with self.queue_lock:
            status = {
                "playback_state": self.playback_state.value,
                "current_session_id": self.current_session_id,
                "active_sessions": len(self.segment_queue),
                "total_queued_segments": sum(len(segments) for segments in self.segment_queue.values()),
                "statistics": self.stats.copy()
            }
            
            # 添加每个会话的详细信息（包括两阶段状态）
            session_details = {}
            for session_id, segments in self.segment_queue.items():
                session_info = self.session_info.get(session_id)
                next_id = self.next_expected_id.get(session_id, 1)
                expected = self.expected_segments.get(session_id, 0)
                state = self.session_state.get(session_id, PlaybackState.IDLE)
                
                session_details[session_id] = {
                    "queued_segments": len(segments),
                    "next_expected_id": next_id,
                    "expected_segments": expected,  # 两阶段：预期片段数
                    "session_state": state.value,  # 两阶段：会话状态
                    "total_segments": session_info.total_segments if session_info else 0,
                    "is_final": session_info.is_final_segment if session_info else False,
                    "phase": "CACHING" if expected == 0 else "DETECTING"  # 当前阶段
                }
            
            status["session_details"] = session_details
            
            return status
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            self.logger.info("开始清理TTS队列管理器")
            
            # 紧急停止
            self.emergency_stop()
            
            # 关闭线程池 - 使用较短的等待时间避免挂起
            if hasattr(self, 'playback_executor'):
                self.playback_executor.shutdown(wait=False)  # 不等待，避免挂起
            
            self.logger.info("TTS队列管理器清理完成")
            
        except Exception as e:
            self.logger.error(f"清理TTS队列管理器失败: {e}")
    
    def __del__(self):
        """析构函数"""
        self.cleanup()