"""
CLI语音客户端主程序

应用程序的入口点和主要控制逻辑。
集成所有模块到主应用程序，实现组件初始化和协调，实现应用程序生命周期管理。
"""

import sys
import os
import time
import threading
from pathlib import Path
from typing import Optional, Dict, Any
from .config import ConfigManager
from .utils.logging import setup_logging, get_logger, log_system_info
from .utils.error_handler import ErrorHandler
from .audio.manager import AudioManager, AudioDevice, AudioLevel
from .connection.manager import ConnectionManager, ConnectionStatus, ServerResponse
from .display.manager import DisplayManager, DisplayState
from .queue.system import QueueSystem, QueueType
from .vad.system import VADSystem, SpeechSegment
from .whisper.engine import WhisperEngine, TranscriptionResult
from .threading_coordinator import ThreadingCoordinator
from .tts_streaming.queue_manager import TTSQueueManager
from .language_filter import LanguageFilter
from .utils.api_logger import APILogger


class CLIVoiceClient:
    """
    CLI语音客户端主类
    
    集成所有模块到主应用程序，实现组件初始化和协调，实现应用程序生命周期管理。
    Requirements: 1.4, 2.4, 10.7
    """
    
    def __init__(self, config_dir: str = "configs"):
        """
        初始化CLI语音客户端
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_manager = ConfigManager(config_dir)
        self.logger = None
        self._initialized = False
        self._running = False
        
        # 核心组件
        self.audio_manager: Optional[AudioManager] = None
        self.connection_manager: Optional[ConnectionManager] = None
        self.display_manager: Optional[DisplayManager] = None
        self.queue_system: Optional[QueueSystem] = None
        self.vad_system: Optional[VADSystem] = None
        self.whisper_engine: Optional[WhisperEngine] = None
        self.error_handler: Optional[ErrorHandler] = None
        self.tts_queue_manager: Optional[TTSQueueManager] = None
        self.language_filter: Optional[LanguageFilter] = None
        self.tts_queue_manager: Optional[TTSQueueManager] = None
        self.api_logger: Optional[APILogger] = None
        
        # 线程协调器
        self.thread_coordinator: Optional[ThreadingCoordinator] = None
        
        # 应用程序状态
        self.selected_device: Optional[AudioDevice] = None
        self.is_listening = False
        self.is_processing = False
        
        # 智能合并和紧急停止相关状态
        self.transcription_buffer = []  # Whisper识别结果缓冲区
        self.buffer_lock = threading.Lock()  # 缓冲区锁
        self.waiting_for_server_response = False  # 是否正在等待服务端返回
        self.current_session_id: Optional[str] = None  # 当前会话ID
        self.vad_speech_started = False  # VAD是否检测到新语音开始
        self.merge_timer: Optional[threading.Timer] = None  # 合并超时定时器
        
        # 新增：暂停发送相关状态
        self.pause_sending_to_server = False  # 是否暂停发送到服务器
        self.pause_resume_timer: Optional[threading.Timer] = None  # 恢复发送定时器
        self.last_speech_end_time = 0  # 最后一次语音结束时间
        
        # 新增：session超时管理
        self.session_timeout_timer: Optional[threading.Timer] = None  # session超时定时器
        self.last_tts_segment_time: float = 0  # 最后一次收到TTS片段的时间
        
        # 线程管理
        self.main_thread_lock = threading.Lock()
        self.audio_processing_active = False
        
        # 创建必要的目录
        self._create_directories()
    
    def _create_directories(self):
        """创建必要的目录结构"""
        directories = ["logs", "conversation", "configs"]
        
        for directory in directories:
            Path(directory).mkdir(exist_ok=True)
    
    def initialize_components(self) -> bool:
        """
        初始化所有组件
        
        Returns:
            是否初始化成功
        """
        try:
            # 1. 初始化日志系统
            if not self._initialize_logging():
                return False
            
            # 2. 初始化错误处理器
            if not self._initialize_error_handler():
                return False
            
            # 3. 初始化队列系统
            if not self._initialize_queue_system():
                return False
            
            # 4. 初始化显示管理器
            if not self._initialize_display_manager():
                return False
            
            # 5. 初始化音频管理器
            if not self._initialize_audio_manager():
                return False
            
            # 6. 初始化API日志记录器（必须在连接管理器之前）
            if not self._initialize_api_logger():
                return False
            
            # 7. 初始化连接管理器
            if not self._initialize_connection_manager():
                return False
            
            # 8. 初始化VAD系统
            if not self._initialize_vad_system():
                return False
            
            # 9. 初始化Whisper引擎
            if not self._initialize_whisper_engine():
                return False
            
            # 10. 初始化线程协调器
            if not self._initialize_thread_coordinator():
                return False
            
            # 11. 初始化语言过滤器
            if not self._initialize_language_filter():
                return False
            
            # 12. 初始化TTS流式播放管理器
            if not self._initialize_tts_streaming():
                return False
            
            # 13. 设置组件间的回调和连接
            self._setup_component_connections()
            
            self._initialized = True
            self.logger.info("所有组件初始化完成")
            return True
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"组件初始化失败: {e}")
            else:
                print(f"组件初始化失败: {e}")
            return False
    
    def _initialize_logging(self) -> bool:
        """初始化日志系统"""
        try:
            display_config = self.config_manager.get_display_config()
            
            setup_logging(
                log_level=display_config.log_level,
                log_dir="logs",
                app_name="cli_voice_client"
            )
            
            self.logger = get_logger(__name__)
            self.logger.info("=" * 60)
            self.logger.info("CLI语音客户端启动")
            self.logger.info("=" * 60)
            
            log_system_info()
            return True
            
        except Exception as e:
            print(f"日志系统初始化失败: {e}")
            return False
    
    def _initialize_error_handler(self) -> bool:
        """初始化错误处理器"""
        try:
            self.error_handler = ErrorHandler()
            self.logger.info("错误处理器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"错误处理器初始化失败: {e}")
            return False
    
    def _initialize_queue_system(self) -> bool:
        """初始化队列系统"""
        try:
            self.queue_system = QueueSystem(default_max_size=1000)
            
            # 创建音频处理队列 - 增加队列大小
            self.queue_system.create_queue('audio_processing', max_size=500)
            
            self.logger.info("队列系统初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"队列系统初始化失败: {e}")
            return False
    
    def _initialize_display_manager(self) -> bool:
        """初始化显示管理器"""
        try:
            display_config = self.config_manager.get_display_config()
            self.display_manager = DisplayManager(display_config)
            self.logger.info("显示管理器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"显示管理器初始化失败: {e}")
            return False
    
    def _initialize_audio_manager(self) -> bool:
        """初始化音频管理器"""
        try:
            audio_config = self.config_manager.get_audio_config()
            self.audio_manager = AudioManager(audio_config)
            self.logger.info("音频管理器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"音频管理器初始化失败: {e}")
            return False
    
    def _initialize_connection_manager(self) -> bool:
        """初始化连接管理器"""
        try:
            connection_config = self.config_manager.get_connection_config()
            # 传入API日志记录器
            self.connection_manager = ConnectionManager(connection_config, self.api_logger)
            self.logger.info("连接管理器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"连接管理器初始化失败: {e}")
            return False
    
    def _initialize_vad_system(self) -> bool:
        """初始化VAD系统"""
        try:
            vad_config = self.config_manager.get_vad_config()
            if vad_config.enabled:
                # 获取debug配置
                debug_config = self.config_manager.get_debug_config()
                self.vad_system = VADSystem(vad_config, debug_config)
                
                # 立即设置回调函数，确保在任何音频处理之前设置
                self.logger.info("立即设置VAD回调函数")
                self.vad_system.set_speech_callbacks(
                    start_callback=self._on_speech_start,
                    end_callback=self._on_speech_end
                )
                self.logger.info("VAD回调函数已在初始化时设置")
                
                self.logger.info("VAD系统初始化完成")
            else:
                self.logger.info("VAD系统已禁用")
            return True
        except Exception as e:
            self.logger.error(f"VAD系统初始化失败: {e}")
            return False
    
    def _initialize_thread_coordinator(self) -> bool:
        """初始化线程协调器"""
        try:
            self.thread_coordinator = ThreadingCoordinator()
            
            # 注册各个处理线程
            self._register_processing_threads()
            
            self.logger.info("线程协调器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"线程协调器初始化失败: {e}")
            return False
    
    def _initialize_language_filter(self) -> bool:
        """初始化语言过滤器"""
        try:
            language_filter_config = self.config_manager.get_language_filter_config()
            if language_filter_config.enabled:
                self.language_filter = LanguageFilter(language_filter_config)
                self.logger.info("语言过滤器初始化完成")
            else:
                self.logger.info("语言过滤器已禁用")
            return True
        except Exception as e:
            self.logger.error(f"语言过滤器初始化失败: {e}")
            return False
    
    def _initialize_tts_streaming(self) -> bool:
        """初始化TTS流式播放管理器"""
        try:
            # 加载TTS配置
            tts_config = self.config_manager.get_tts_config()
            
            # 创建TTS队列管理器，传入音频播放和文本显示回调
            self.tts_queue_manager = TTSQueueManager(
                audio_callback=self._tts_audio_callback,
                text_callback=self._tts_text_callback,
                tts_config=tts_config,
                session_completed_callback=self._on_tts_session_completed
            )
            self.logger.info("TTS流式播放管理器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"TTS流式播放管理器初始化失败: {e}")
            return False
    
    def _initialize_api_logger(self) -> bool:
        """初始化API日志记录器"""
        try:
            api_logging_config = self.config_manager.get_api_logging_config()
            self.api_logger = APILogger(api_logging_config)
            self.logger.info("API日志记录器初始化完成")
            return True
        except Exception as e:
            self.logger.error(f"API日志记录器初始化失败: {e}")
            return False
    
    def _register_processing_threads(self):
        """注册处理线程"""
        try:
            # 注册音频处理线程
            self.thread_coordinator.register_thread(
                name="audio_processor",
                target=self._audio_processing_thread,
                daemon=True
            )
            
            # 注册VAD处理线程
            if self.vad_system:
                self.thread_coordinator.register_thread(
                    name="vad_processor", 
                    target=self._vad_processing_thread,
                    daemon=True
                )
            
            # 注册连接监控线程
            self.thread_coordinator.register_thread(
                name="connection_monitor",
                target=self._connection_monitoring_thread,
                daemon=True
            )
            
            # 注册响应处理线程
            self.thread_coordinator.register_thread(
                name="response_processor",
                target=self._response_processing_thread,
                daemon=True
            )
            
            self.logger.info("处理线程注册完成")
            
        except Exception as e:
            self.logger.error(f"注册处理线程失败: {e}")
    
    def _audio_processing_thread(self, stop_event, global_stop_event, message_queue, **kwargs):
        """音频处理线程"""
        self.logger.info("音频处理线程启动")
        
        try:
            while not stop_event.is_set() and not global_stop_event.is_set():
                try:
                    if self.audio_processing_active and self.audio_manager and self.audio_manager.is_recording:
                        # 处理音频级别更新等
                        time.sleep(0.01)  # 高频率处理
                    else:
                        time.sleep(0.1)  # 低频率等待
                        
                except Exception as e:
                    self.logger.error(f"音频处理线程错误: {e}")
                    time.sleep(0.1)
                    
        except Exception as e:
            self.logger.error(f"音频处理线程异常: {e}")
        finally:
            self.logger.info("音频处理线程停止")
    
    def _vad_processing_thread(self, stop_event, global_stop_event, message_queue, **kwargs):
        """VAD处理线程 - 处理音频队列中的数据"""
        self.logger.info("VAD处理线程启动")
        
        processed_count = 0
        last_log_time = time.time()
        last_status_log_time = time.time()
        consecutive_empty_count = 0
        
        try:
            while not stop_event.is_set() and not global_stop_event.is_set():
                try:
                    if self.vad_system and self.is_listening and self.queue_system:
                        # 从队列获取音频数据
                        try:
                            audio_item = self.queue_system.get_item('audio_processing', timeout=0.05)
                            if audio_item and audio_item.get('type') == 'vad_audio':
                                processed_count += 1
                                consecutive_empty_count = 0  # 重置空队列计数
                                
                                # 处理VAD音频数据
                                audio_data = audio_item['data']
                                timestamp = audio_item['timestamp']
                                
                                # 在独立线程中处理VAD
                                segment = self.vad_system.process_audio_chunk(audio_data, timestamp)
                                if segment:
                                    # 语音片段完成，记录日志但不发送给Whisper（通过回调机制发送）
                                    self.logger.info(f"[VAD_THREAD_SEGMENT] VAD检测到语音片段: 时长={segment.end_time - segment.start_time:.2f}秒, 音频长度={len(segment.audio_data)} 样本")
                                    self.logger.info(f"[VAD_THREAD_CALLBACK] 语音片段将通过回调机制发送给Whisper")
                                
                                # 定期记录处理统计
                                current_time = time.time()
                                if current_time - last_log_time > 30.0:  # 每30秒记录一次
                                    queue_size = self.queue_system.get_queue_size('audio_processing')
                                    self.logger.debug(f"VAD处理统计: 已处理{processed_count}个音频块, 当前队列大小: {queue_size}")
                                    last_log_time = current_time
                                
                                # 定期记录VAD状态
                                if current_time - last_status_log_time > 10.0:  # 每10秒记录一次状态
                                    vad_status = self.vad_system.get_vad_status()
                                    self.logger.debug(f"VAD状态: {vad_status}")
                                    last_status_log_time = current_time
                                    
                            else:
                                consecutive_empty_count += 1
                                # 如果连续多次队列为空，增加休眠时间
                                if consecutive_empty_count > 20:
                                    time.sleep(0.1)  # 100ms
                                else:
                                    time.sleep(0.01)  # 10ms
                        
                        except Exception as queue_error:
                            # 队列为空或其他错误，继续循环
                            if "Empty" not in str(queue_error):
                                self.logger.error(f"VAD队列处理错误: {queue_error}")
                            consecutive_empty_count += 1
                            time.sleep(0.01)
                    else:
                        time.sleep(0.1)  # 如果VAD未启用，休眠
                    
                except Exception as e:
                    self.logger.error(f"VAD处理线程错误: {e}")
                    time.sleep(0.1)
                    
        except Exception as e:
            self.logger.error(f"VAD处理线程异常: {e}")
        finally:
            self.logger.info(f"VAD处理线程停止，总共处理了{processed_count}个音频块")
    
    def _connection_monitoring_thread(self, stop_event, global_stop_event, message_queue, **kwargs):
        """连接监控线程"""
        self.logger.info("连接监控线程启动")
        
        try:
            while not stop_event.is_set() and not global_stop_event.is_set():
                try:
                    if self.connection_manager:
                        status = self.connection_manager.get_connection_status()
                        
                        # 如果连接状态为ERROR或RECONNECTING，停止麦克风监控
                        if status in [ConnectionStatus.ERROR, ConnectionStatus.RECONNECTING]:
                            if self.is_listening:
                                self.pause_microphone_monitoring()
                        
                        # 如果连接恢复，重新启动麦克风监控
                        elif status == ConnectionStatus.CONNECTED and not self.is_listening:
                            self.resume_microphone_monitoring()
                    
                    time.sleep(5.0)  # 每5秒检查一次连接状态
                    
                except Exception as e:
                    self.logger.error(f"连接监控线程错误: {e}")
                    time.sleep(5.0)
                    
        except Exception as e:
            self.logger.error(f"连接监控线程异常: {e}")
        finally:
            self.logger.info("连接监控线程停止")
    
    def _response_processing_thread(self, stop_event, global_stop_event, message_queue, **kwargs):
        """响应处理线程 - 现在只处理其他响应相关任务，不重复处理服务器响应"""
        self.logger.info("响应处理线程启动")
        
        try:
            while not stop_event.is_set() and not global_stop_event.is_set():
                try:
                    # 响应处理现在通过回调机制完成，这里可以处理其他响应相关任务
                    # 比如响应统计、日志记录等
                    
                    time.sleep(0.5)  # 降低频率，因为不需要频繁处理
                    
                except Exception as e:
                    self.logger.error(f"响应处理线程错误: {e}")
                    time.sleep(0.5)
                    
        except Exception as e:
            self.logger.error(f"响应处理线程异常: {e}")
        finally:
            self.logger.info("响应处理线程停止")
    
    def _initialize_whisper_engine(self) -> bool:
        """初始化ASR引擎（Whisper或FunASR）"""
        try:
            # 使用新的ASR配置
            asr_config = self.config_manager.get_asr_config()
            
            if not asr_config.enabled:
                self.logger.info("ASR引擎已禁用")
                return True
            
            # 使用工厂方法创建ASR引擎
            from .asr import create_asr_engine
            self.whisper_engine = create_asr_engine(asr_config)
            
            if self.whisper_engine is None:
                self.logger.error("ASR引擎创建失败")
                return False
            
            # 加载模型
            if not self.whisper_engine.load_model():
                self.logger.error(f"{asr_config.engine_type.upper()} 模型加载失败")
                return False
            
            self.logger.info(f"{asr_config.engine_type.upper()} 引擎初始化完成")
            return True
            
        except Exception as e:
            self.logger.error(f"ASR引擎初始化失败: {e}")
            return False
    
    def _setup_component_connections(self):
        """设置组件间的回调和连接"""
        try:
            self.logger.info(f"[SETUP_CONNECTIONS] 开始设置组件连接")
            
            # 设置音频级别回调
            if self.audio_manager and self.display_manager:
                self.audio_manager.set_level_callback(self._on_audio_level_update)
                self.logger.info(f"[SETUP_AUDIO_LEVEL] 音频级别回调已设置")
            
            # 设置VAD音频数据回调
            if self.audio_manager and self.vad_system:
                self.audio_manager.set_vad_callback(self._on_audio_data_for_vad)
                self.logger.info(f"[SETUP_VAD_AUDIO] VAD音频数据回调已设置")
            
            # 设置连接状态回调
            if self.connection_manager and self.display_manager:
                self.connection_manager.set_status_callback(self._on_connection_status_change)
                self.connection_manager.set_response_callback(self._on_server_response)
                self.connection_manager.set_reconnect_callback(self._on_reconnect_needed)
                self.connection_manager.set_request_accepted_callback(self._on_request_accepted)
                self.connection_manager.set_stream_completed_callback(self._on_stream_completed)
                
                # 设置TTS流式回调
                if self.tts_queue_manager:
                    self.connection_manager._response_handler.set_tts_stream_callback(self._on_tts_segment_stream)
                    self.logger.info(f"[SETUP_TTS_STREAM] TTS流式回调已设置")
                
                self.logger.info(f"[SETUP_CONNECTION] 连接状态回调已设置")
            
            # 设置VAD回调 - 已在VAD初始化时设置
            self.logger.info(f"[SETUP_VAD_CALLBACKS] VAD回调已在初始化时设置")
            if self.vad_system:
                # 验证回调是否正确设置
                if self.vad_system.speech_end_callback is None:
                    self.logger.error(f"[SETUP_VAD_CALLBACKS_VERIFY_FAIL] 回调设置失败！重新设置...")
                    self.vad_system.set_speech_callbacks(
                        start_callback=self._on_speech_start,
                        end_callback=self._on_speech_end
                    )
                else:
                    self.logger.info(f"[SETUP_VAD_CALLBACKS_VERIFY_OK] 回调设置验证成功")
            else:
                self.logger.warning(f"[SETUP_VAD_CALLBACKS_NONE] VAD系统未初始化")
            
            # 设置Whisper回调
            if self.whisper_engine:
                self.whisper_engine.set_result_callback(self._on_transcription_result)
                self.whisper_engine.set_error_callback(self._on_transcription_error)
                self.logger.info(f"[SETUP_WHISPER] Whisper回调已设置")
            
            self.logger.info("组件连接设置完成")
            
        except Exception as e:
            self.logger.error(f"[SETUP_CONNECTIONS_ERROR] 设置组件连接失败: {e}")
    
    def start_application(self) -> None:
        """启动应用程序"""
        if not self._initialized:
            if not self.initialize_components():
                if self.logger:
                    self.logger.error("初始化失败，无法启动应用程序")
                else:
                    print("初始化失败，无法启动应用程序")
                return
        
        self.logger.info("应用程序启动中...")
        
        try:
            self._running = True
            
            # 显示启动屏幕
            self.display_manager.show_startup_screen()
            
            # 执行主应用程序流程
            self._run_main_flow()
            
        except KeyboardInterrupt:
            self.logger.info("收到中断信号，正在关闭...")
            self.shutdown()
        except Exception as e:
            self.logger.error(f"应用程序运行错误: {e}")
            if self.error_handler:
                self.error_handler.handle_application_error(e)
            self.shutdown()
    
    def _run_main_flow(self):
        """运行主应用程序流程"""
        try:
            # 1. 设备选择流程
            if not self._device_selection_flow():
                return
            
            # 2. 连接建立流程
            if not self._connection_flow():
                return
            
            # 3. 启动语音处理
            if not self._start_voice_processing():
                return
            
            # 4. 主循环
            self._main_loop()
            
        except Exception as e:
            self.logger.error(f"主流程执行失败: {e}")
            raise
    
    def _device_selection_flow(self) -> bool:
        """设备选择流程"""
        try:
            # 扫描音频设备
            devices = self.audio_manager.list_audio_devices()
            
            if not devices:
                self.display_manager.show_error("未检测到可用的音频输入设备")
                return False
            
            # 显示设备选择界面
            device_index = self.display_manager.show_device_selection(devices)
            
            if device_index == -1:
                self.logger.info("用户取消设备选择")
                return False
            
            # 选择设备
            selected_device = devices[device_index]
            if not self.audio_manager.select_device(selected_device.index):
                self.display_manager.show_error("设备选择失败", "设备错误")
                return False
            
            self.selected_device = selected_device
            self.logger.info(f"设备选择成功: {selected_device.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"设备选择流程失败: {e}")
            self.display_manager.show_error(f"设备选择失败: {e}", "设备错误")
            return False
    
    def _connection_flow(self) -> bool:
        """连接建立流程"""
        try:
            # 显示连接状态
            self.display_manager.show_connection_status(ConnectionStatus.CONNECTING, "正在连接服务器...")
            
            # 尝试连接
            max_retries = 3
            for attempt in range(max_retries):
                if self.connection_manager.connect():
                    self.logger.info("服务器连接成功")
                    return True
                
                self.logger.warning(f"连接尝试 {attempt + 1}/{max_retries} 失败")
                
                if attempt < max_retries - 1:
                    # 询问用户是否继续尝试
                    choice = self.display_manager.prompt_user_choice(
                        "连接失败，是否继续尝试？",
                        ["继续尝试", "退出程序"]
                    )
                    
                    if choice != 0:  # 用户选择退出
                        return False
                    
                    time.sleep(2)  # 等待2秒后重试
            
            # 所有尝试都失败
            self.display_manager.show_error("无法连接到服务器", "连接错误")
            return False
            
        except Exception as e:
            self.logger.error(f"连接流程失败: {e}")
            self.display_manager.show_error(f"连接失败: {e}", "连接错误")
            return False
    
    def _start_voice_processing(self) -> bool:
        """启动语音处理"""
        try:
            # 启动音频录制
            if not self.audio_manager.start_recording():
                self.display_manager.show_error("无法启动音频录制", "音频错误")
                return False
            
            # 启动Whisper异步处理
            if self.whisper_engine and not self.whisper_engine.start_async_processing():
                self.display_manager.show_error("无法启动语音识别", "识别错误")
                return False
            
            # 启动所有处理线程
            if not self.thread_coordinator.start_all_threads():
                self.display_manager.show_error("无法启动处理线程", "系统错误")
                return False
            
            # 启动显示更新
            self.display_manager.start_real_time_display()
            
            # 显示监听状态
            self.display_manager.show_listening_status()
            
            self.is_listening = True
            self.audio_processing_active = True
            self.logger.info("语音处理已启动")
            return True
            
        except Exception as e:
            self.logger.error(f"启动语音处理失败: {e}")
            self.display_manager.show_error(f"启动语音处理失败: {e}", "系统错误")
            return False
    
    def _main_loop(self):
        """主循环"""
        self.logger.info("进入主循环")
        
        try:
            while self._running:
                # 主循环现在主要负责协调和监控
                # 具体的处理工作由各个独立线程完成
                
                # 检查线程健康状态
                if self.thread_coordinator and not self.thread_coordinator.is_healthy():
                    self.logger.warning("检测到线程异常")
                    # 可以在这里实现线程重启逻辑
                
                # 处理主线程消息
                if self.thread_coordinator:
                    message = self.thread_coordinator.receive_message("main", timeout=0.1)
                    if message:
                        self._handle_main_thread_message(message)
                
                # 短暂休眠
                time.sleep(0.1)
                
        except Exception as e:
            self.logger.error(f"主循环错误: {e}")
            raise
    
    def _handle_main_thread_message(self, message):
        """处理主线程消息"""
        try:
            # 处理来自其他线程的消息
            self.logger.debug(f"收到主线程消息: {message}")
        except Exception as e:
            self.logger.error(f"处理主线程消息失败: {e}")
    
    def _handle_server_response(self, response: ServerResponse):
        """处理服务器响应"""
        try:
            # 显示文本响应
            if response.text:
                self.display_manager.show_server_response(response.text, response.has_audio)
            
            # 播放音频响应
            if response.has_audio and response.audio_data:
                self.audio_manager.play_audio_async(response.audio_data, response.sample_rate)
            
        except Exception as e:
            self.logger.error(f"处理服务器响应失败: {e}")
    
    # 回调函数
    def _on_audio_data_for_vad(self, audio_data: bytes, timestamp: float):
        """音频数据VAD处理回调 - 异步处理避免阻塞音频线程"""
        try:
            if self.vad_system and self.is_listening:
                # 将音频数据放入队列，避免在音频回调线程中处理
                if self.queue_system:
                    audio_item = {
                        'type': 'vad_audio',
                        'data': audio_data,
                        'timestamp': timestamp
                    }
                    try:
                        # 增加超时时间，避免音频数据丢失
                        self.queue_system.put_item('audio_processing', audio_item, timeout=0.01)
                        # 只在第一次或每1000次记录一次，避免日志洪水
                        if not hasattr(self, '_audio_queue_count'):
                            self._audio_queue_count = 0
                        self._audio_queue_count += 1
                        if self._audio_queue_count == 1 or self._audio_queue_count % 1000 == 0:
                            self.logger.debug(f"[AUDIO_QUEUE] 音频数据已放入队列，第{self._audio_queue_count}次")
                    except Exception as e:
                        # 队列满时记录警告，但不要过于频繁
                        if not hasattr(self, '_queue_full_count'):
                            self._queue_full_count = 0
                        self._queue_full_count += 1
                        if self._queue_full_count % 100 == 1:
                            self.logger.warning(f"[AUDIO_QUEUE_FULL] VAD音频队列已满，丢弃音频数据 (已发生{self._queue_full_count}次)")
        except Exception as e:
            self.logger.error(f"[AUDIO_VAD_ERROR] VAD音频数据处理失败: {e}")
    
    def _on_audio_level_update(self, level: AudioLevel):
        """音频级别更新回调"""
        try:
            if self.display_manager:
                self.display_manager.show_audio_level(level)
        except Exception as e:
            self.logger.error(f"音频级别更新回调失败: {e}")
    
    def _on_connection_status_change(self, status: ConnectionStatus):
        """连接状态变化回调"""
        try:
            if self.display_manager:
                self.display_manager.show_connection_status(status)
        except Exception as e:
            self.logger.error(f"连接状态回调失败: {e}")
    
    def _on_server_response(self, response: ServerResponse):
        """服务器响应回调"""
        try:
            self._handle_server_response(response)
        except Exception as e:
            self.logger.error(f"服务器响应回调失败: {e}")
    
    def _on_speech_start(self):
        """语音开始回调"""
        try:
            self.logger.debug("检测到语音开始")
            self.vad_speech_started = True
            
            # 【新增】设置暂停发送标志
            with self.buffer_lock:
                self.pause_sending_to_server = True
                self.logger.info("🔴 VAD检测到语音开始，暂停发送到服务器")
                
                # 取消恢复发送定时器（如果存在）
                if self.pause_resume_timer:
                    self.pause_resume_timer.cancel()
                    self.pause_resume_timer = None
                    self.logger.debug("取消恢复发送定时器")
            
            # 检查是否需要触发紧急停止
            if self.waiting_for_server_response and self.current_session_id:
                self.logger.info(f"检测到新语音，触发紧急停止: session_id={self.current_session_id}")
                self._emergency_stop_client()
            
        except Exception as e:
            self.logger.error(f"语音开始回调失败: {e}")
    
    def _on_speech_end(self, segment: SpeechSegment):
        """语音结束回调"""
        try:
            self.logger.info(f"[MAIN_SPEECH_END] 收到语音结束回调，片段时长: {segment.end_time - segment.start_time:.2f}秒")
            self.logger.debug("检测到语音结束，开始识别")
            
            # 【新增】记录语音结束时间
            self.last_speech_end_time = time.time()
            
            # 【新增】启动/重置恢复发送定时器
            self._start_pause_resume_timer()
            
            # 显示识别状态
            if self.display_manager:
                self.display_manager.show_recognition_result("正在识别...")
            
            # 发送到Whisper进行识别
            self.logger.info(f"[MAIN_WHISPER_CHECK] 检查Whisper引擎: {self.whisper_engine is not None}")
            if self.whisper_engine:
                self.logger.info(f"[MAIN_WHISPER_SENDING] 正在发送语音片段到Whisper")
                success = self.whisper_engine.transcribe_async(segment)
                if success:
                    self.logger.info(f"[MAIN_WHISPER_SUCCESS] 语音片段已成功发送给Whisper")
                else:
                    self.logger.warning(f"[MAIN_WHISPER_FAILED] Whisper队列已满，语音片段被丢弃")
            else:
                self.logger.error(f"[MAIN_WHISPER_NONE] Whisper引擎未初始化")
                
        except Exception as e:
            self.logger.error(f"[MAIN_SPEECH_END_ERROR] 语音结束回调失败: {e}")
    
    def _on_transcription_result(self, result: TranscriptionResult):
        """转录结果回调"""
        try:
            if result.text:
                self.logger.info(f"识别结果: {result.text}")
                
                # 语言过滤检查
                whisper_language = getattr(result, 'language', None)
                is_allowed_language = True
                
                if self.language_filter and self.language_filter.config.enabled:
                    filter_result = self.language_filter.filter_text(result.text, whisper_language)
                    
                    if not filter_result.allowed:
                        self.logger.info(f"文本被语言过滤器阻止: {filter_result.filtered_reason}")
                        self.logger.info(f"检测到的语言: {filter_result.detected_languages}")
                        is_allowed_language = False
                        
                        # 显示过滤信息
                        if self.display_manager:
                            self.display_manager.show_recognition_result(
                                f"[已过滤] {result.text} (原因: {filter_result.filtered_reason})"
                            )
                    else:
                        self.logger.debug(f"文本通过语言过滤: {filter_result.filtered_reason}")
                        self.logger.debug(f"检测到的语言: {filter_result.detected_languages}")
                
                # 检查是否启用智能合并
                whisper_config = self.config_manager.get_whisper_config()
                if whisper_config.enable_smart_merge:
                    self._handle_smart_merge(result, is_allowed_language)
                else:
                    # 不启用智能合并，直接发送
                    if is_allowed_language:
                        self._send_text_to_server(result.text)
                
            else:
                self.logger.debug("识别结果为空")
                
        except Exception as e:
            self.logger.error(f"转录结果回调失败: {e}")
    
    def _handle_smart_merge(self, result: TranscriptionResult, is_allowed_language: bool):
        """处理智能合并逻辑"""
        try:
            with self.buffer_lock:
                # 如果语言不在允许列表中
                if not is_allowed_language:
                    # 如果缓冲区有内容，先发送缓冲区
                    if self.transcription_buffer:
                        self.logger.info(f"检测到非允许语言，发送缓冲区内容: {len(self.transcription_buffer)}个片段")
                        # 重置暂停标志，强制发送
                        self.pause_sending_to_server = False
                        self._send_buffered_text()
                    # 当前结果不加入缓冲区
                    return
                
                # 语言在允许列表中，加入缓冲区
                self.transcription_buffer.append(result.text)
                self.logger.info(f"识别结果加入缓冲区: '{result.text}' (缓冲区大小: {len(self.transcription_buffer)})")
                
                # 显示识别结果
                if self.display_manager:
                    self.display_manager.show_recognition_result(result.text)
                
                # 取消之前的合并超时定时器
                if self.merge_timer:
                    self.merge_timer.cancel()
                    self.merge_timer = None
                
                # 【修改】检查是否应该发送
                # 只有在没有暂停标志且Whisper空闲时才发送
                if not self.pause_sending_to_server:
                    if self.whisper_engine and self.whisper_engine.is_idle():
                        self.logger.info("Whisper空闲且未暂停，发送合并文本")
                        self._send_buffered_text()
                    else:
                        # Whisper还在处理，设置合并超时定时器
                        whisper_config = self.config_manager.get_whisper_config()
                        self.merge_timer = threading.Timer(
                            whisper_config.merge_wait_timeout,
                            self._on_merge_timeout
                        )
                        self.merge_timer.daemon = True
                        self.merge_timer.start()
                        self.logger.info(f"Whisper忙碌，等待更多识别结果 (超时: {whisper_config.merge_wait_timeout}秒)")
                else:
                    self.logger.info(f"🔴 暂停发送中，识别结果已缓冲，等待恢复发送定时器触发")
                    
        except Exception as e:
            self.logger.error(f"智能合并处理失败: {e}")
    
    def _on_merge_timeout(self):
        """合并超时回调"""
        try:
            with self.buffer_lock:
                if self.transcription_buffer:
                    self.logger.info(f"合并等待超时，发送缓冲区内容: {len(self.transcription_buffer)}个片段")
                    self._send_buffered_text()
        except Exception as e:
            self.logger.error(f"合并超时处理失败: {e}")
    
    def _start_pause_resume_timer(self):
        """启动/重置恢复发送定时器"""
        try:
            with self.buffer_lock:
                # 取消之前的定时器
                if self.pause_resume_timer:
                    self.pause_resume_timer.cancel()
                    self.pause_resume_timer = None
                
                # 只有在暂停状态下才启动定时器
                if self.pause_sending_to_server:
                    whisper_config = self.config_manager.get_whisper_config()
                    self.pause_resume_timer = threading.Timer(
                        whisper_config.pause_resume_timeout,
                        self._on_pause_resume_timeout
                    )
                    self.pause_resume_timer.daemon = True
                    self.pause_resume_timer.start()
                    self.logger.debug(f"启动恢复发送定时器: {whisper_config.pause_resume_timeout}秒")
                    
        except Exception as e:
            self.logger.error(f"启动恢复发送定时器失败: {e}")
    
    def _on_pause_resume_timeout(self):
        """恢复发送超时回调"""
        try:
            with self.buffer_lock:
                self.logger.info("🟢 恢复发送超时，检查是否应该发送缓冲区内容")
                
                # 重置暂停标志
                self.pause_sending_to_server = False
                self.pause_resume_timer = None
                
                # 如果缓冲区有内容且Whisper空闲，发送
                if self.transcription_buffer:
                    if self.whisper_engine and self.whisper_engine.is_idle():
                        self.logger.info(f"Whisper空闲，发送缓冲区内容: {len(self.transcription_buffer)}个片段")
                        self._send_buffered_text()
                    else:
                        # Whisper还在处理，启动合并超时定时器
                        whisper_config = self.config_manager.get_whisper_config()
                        if self.merge_timer:
                            self.merge_timer.cancel()
                        self.merge_timer = threading.Timer(
                            whisper_config.merge_wait_timeout,
                            self._on_merge_timeout
                        )
                        self.merge_timer.daemon = True
                        self.merge_timer.start()
                        self.logger.info(f"Whisper忙碌，等待识别完成 (超时: {whisper_config.merge_wait_timeout}秒)")
                        
        except Exception as e:
            self.logger.error(f"恢复发送超时处理失败: {e}")
    
    def _start_session_timeout_timer(self):
        """启动session超时定时器"""
        try:
            # 取消之前的定时器
            if self.session_timeout_timer:
                self.session_timeout_timer.cancel()
                self.session_timeout_timer = None
            
            # 只有在有活跃session时才启动定时器
            if self.current_session_id:
                tts_config = self.config_manager.get_tts_config()
                self.session_timeout_timer = threading.Timer(
                    tts_config.session_timeout,
                    self._on_session_timeout
                )
                self.session_timeout_timer.daemon = True
                self.session_timeout_timer.start()
                self.logger.debug(f"启动session超时定时器: {tts_config.session_timeout}秒, session={self.current_session_id}")
                
        except Exception as e:
            self.logger.error(f"启动session超时定时器失败: {e}")
    
    def _reset_session_timeout_timer(self):
        """重置session超时定时器"""
        try:
            # 取消旧定时器并启动新定时器
            if self.session_timeout_timer:
                self.session_timeout_timer.cancel()
            
            if self.current_session_id:
                tts_config = self.config_manager.get_tts_config()
                self.session_timeout_timer = threading.Timer(
                    tts_config.session_timeout,
                    self._on_session_timeout
                )
                self.session_timeout_timer.daemon = True
                self.session_timeout_timer.start()
                self.logger.debug(f"重置session超时定时器: {tts_config.session_timeout}秒")
                
        except Exception as e:
            self.logger.error(f"重置session超时定时器失败: {e}")
    
    def _cancel_session_timeout_timer(self):
        """取消session超时定时器"""
        try:
            if self.session_timeout_timer:
                self.session_timeout_timer.cancel()
                self.session_timeout_timer = None
                self.logger.debug("取消session超时定时器")
        except Exception as e:
            self.logger.error(f"取消session超时定时器失败: {e}")
    
    def _on_session_timeout(self):
        """session超时回调"""
        try:
            self.logger.warning(f"⏱️ Session超时，长时间未收到TTS片段: session={self.current_session_id}")
            
            # 立即停止音频播放
            if self.audio_manager:
                self.audio_manager.set_stop_playback_flag()
            
            # 停止TTS播放
            if self.tts_queue_manager:
                self.tts_queue_manager.emergency_stop()
            
            # 重置session状态
            self._reset_session_state()
            
            self.logger.info("✅ Session超时处理完成，已重置状态")
            
        except Exception as e:
            self.logger.error(f"Session超时处理失败: {e}")
    
    def _reset_session_state(self):
        """重置session状态（内部方法）"""
        try:
            self.logger.info(f"🔄 重置session状态: {self.current_session_id}")
            
            # 重置所有session相关状态
            self.waiting_for_server_response = False
            self.current_session_id = None
            self.vad_speech_started = False
            self.last_tts_segment_time = 0
            
            # 取消session超时定时器
            self._cancel_session_timeout_timer()
            
        except Exception as e:
            self.logger.error(f"重置session状态失败: {e}")
    
    def _send_buffered_text(self):
        """发送缓冲区中的文本（需要在buffer_lock内调用）"""
        try:
            if not self.transcription_buffer:
                return
            
            # 合并所有文本
            merged_text = " ".join(self.transcription_buffer)
            self.logger.info(f"发送合并文本: '{merged_text}' (来自{len(self.transcription_buffer)}个片段)")
            
            # 清空缓冲区
            self.transcription_buffer.clear()
            
            # 取消所有定时器
            if self.merge_timer:
                self.merge_timer.cancel()
                self.merge_timer = None
            
            if self.pause_resume_timer:
                self.pause_resume_timer.cancel()
                self.pause_resume_timer = None
            
            # 重置暂停标志
            self.pause_sending_to_server = False
            
            # 发送到服务器
            self._send_text_to_server(merged_text)
            
        except Exception as e:
            self.logger.error(f"发送缓冲文本失败: {e}")
    
    def _send_text_to_server(self, text: str):
        """发送文本到服务器并更新状态"""
        try:
            if self.connection_manager:
                self.connection_manager.send_text(text)
                
                # 标记开始等待服务器响应
                self.waiting_for_server_response = True
                self.current_session_id = None  # 等待服务端返回session_id
                self.vad_speech_started = False  # 重置VAD标志
                
                self.logger.info(f"文本已发送，等待服务器响应: '{text[:50]}...'")
                
                # 显示等待响应状态
                if self.display_manager:
                    self.display_manager.show_waiting_response()
                    
        except Exception as e:
            self.logger.error(f"发送文本到服务器失败: {e}")
    
    def _on_transcription_error(self, error: Exception):
        """转录错误回调"""
        try:
            self.logger.error(f"语音识别错误: {error}")
            if self.display_manager:
                self.display_manager.show_error(f"语音识别失败: {error}", "识别错误")
        except Exception as e:
            self.logger.error(f"转录错误回调失败: {e}")
    
    def _on_reconnect_needed(self, need_reconnect: bool):
        """重连需要回调"""
        try:
            if need_reconnect:
                self.logger.info("收到重连请求，启动重连流程")
                self._handle_reconnection()
        except Exception as e:
            self.logger.error(f"重连回调失败: {e}")
    
    def _on_tts_session_completed(self, session_id: str):
        """TTS会话完成回调（只设置标志，不阻塞）"""
        try:
            self.logger.info(f"TTS会话播放完成: {session_id}")
            
            # 检查是否是当前会话
            if session_id == self.current_session_id:
                self.logger.info(f"✅ 重置当前会话: {session_id}")
                
                # 取消session超时定时器
                self._cancel_session_timeout_timer()
                
                # 重置状态
                self.waiting_for_server_response = False
                self.current_session_id = None
                self.vad_speech_started = False
                self.last_tts_segment_time = 0
                self.logger.info("所有音频播放完成，重置等待状态")
                
        except Exception as e:
            self.logger.error(f"TTS会话完成回调失败: {e}")
    
    def _on_request_accepted(self, session_id: str):
        """请求接受回调"""
        try:
            self.logger.info(f"✅ 请求已接受，设置当前会话: {session_id}")
            self.current_session_id = session_id
            self.last_tts_segment_time = time.time()
            
            # 启动session超时定时器
            self._start_session_timeout_timer()
            
            # waiting_for_server_response 保持 True
            
        except Exception as e:
            self.logger.error(f"请求接受回调失败: {e}")
    
    def _on_stream_completed(self, session_id: str):
        """流完成回调"""
        try:
            self.logger.info(f"流已完成，session_id={session_id}")
            
            # 验证session
            if session_id != self.current_session_id:
                self.logger.warning(f"⚠️ 流完成session不匹配: "
                                  f"收到={session_id}, 当前={self.current_session_id}")
                return
            
            # 注意：不在这里重置waiting_for_server_response
            # 因为音频可能还在播放，等待TTS会话完成回调
            
        except Exception as e:
            self.logger.error(f"流完成回调失败: {e}")
    
    def _emergency_stop_client(self):
        """紧急停止客户端"""
        try:
            self.logger.info("🛑 执行客户端紧急停止")
            
            # 1. 立即停止音频播放
            if self.audio_manager:
                self.audio_manager.set_stop_playback_flag()
            
            # 2. 发送紧急停止到服务端
            if self.connection_manager and self.current_session_id:
                self.connection_manager.send_emergency_stop(self.current_session_id, stop_all_sessions=False)
            
            # 3. 清空TTS播放队列
            if self.tts_queue_manager:
                self.tts_queue_manager.emergency_stop()
            
            # 4. 取消session超时定时器
            self._cancel_session_timeout_timer()
            
            # 5. 重置状态（不清空transcription_buffer）
            self.waiting_for_server_response = False
            self.current_session_id = None
            self.vad_speech_started = False
            self.last_tts_segment_time = 0
            
            # 6. 取消所有其他定时器
            if self.merge_timer:
                self.merge_timer.cancel()
                self.merge_timer = None
            
            if self.pause_resume_timer:
                self.pause_resume_timer.cancel()
                self.pause_resume_timer = None
            
            # 7. 重置暂停标志（紧急停止后允许发送新的识别结果）
            self.pause_sending_to_server = False
            
            self.logger.info("✅ 客户端紧急停止完成")
            
        except Exception as e:
            self.logger.error(f"客户端紧急停止失败: {e}")
    
    def _on_tts_segment_stream(self, session_id: str, segment_data: Dict, session_info_data: Dict):
        """TTS片段流式回调"""
        try:
            # 严格的session验证
            if self.current_session_id is None:
                self.logger.warning(f"⚠️ 当前没有活跃会话，忽略TTS片段: session_id={session_id}")
                return
            
            if session_id != self.current_session_id:
                self.logger.warning(f"⚠️ TTS片段session不匹配，忽略: "
                                  f"收到={session_id}, 当前={self.current_session_id}")
                return
            
            # 更新最后收到TTS片段的时间
            self.last_tts_segment_time = time.time()
            
            # 重置session超时定时器
            self._reset_session_timeout_timer()
            
            # 原有逻辑：添加片段到队列
            if self.tts_queue_manager:
                success = self.tts_queue_manager.add_segment(session_id, segment_data, session_info_data)
                if success:
                    self.logger.debug(f"TTS片段已添加到队列: 会话={session_id}, 序列={segment_data.get('sequence_id', 0)}")
                else:
                    self.logger.error(f"TTS片段添加失败: 会话={session_id}")
                    
        except Exception as e:
            self.logger.error(f"TTS片段流式回调失败: {e}")
    
    def _tts_audio_callback(self, audio_data: bytes, sample_rate: int):
        """TTS音频播放回调 - 使用同步播放确保顺序播放"""
        try:
            if self.audio_manager:
                # 使用同步播放方法，阻塞直到播放完成
                success = self.audio_manager.play_audio_sync(audio_data, sample_rate)
                if not success:
                    self.logger.warning("TTS音频播放失败")
        except Exception as e:
            self.logger.error(f"TTS音频播放回调失败: {e}")
    
    def _tts_text_callback(self, text: str):
        """TTS文本显示回调"""
        try:
            if self.display_manager:
                self.display_manager.show_server_response(text, has_audio=True)
        except Exception as e:
            self.logger.error(f"TTS文本显示回调失败: {e}")
    
    def _handle_reconnection(self):
        """处理重连流程"""
        try:
            # 使用专门的方法暂停麦克风监控
            self.pause_microphone_monitoring()
            
            # 显示重连状态
            if self.display_manager:
                self.display_manager.show_connection_status(
                    ConnectionStatus.RECONNECTING, 
                    "连接断开，正在尝试重连..."
                )
            
            # 使用与初始连接相同的逻辑进行重连
            max_retries = 3
            for attempt in range(max_retries):
                self.logger.info(f"重连尝试 {attempt + 1}/{max_retries}")
                
                if self.connection_manager.reconnect_with_user_confirmation():
                    self.logger.info("重连成功，恢复麦克风监控")
                    
                    # 使用专门的方法恢复麦克风监控
                    if self.resume_microphone_monitoring():
                        # 显示监听状态
                        if self.display_manager:
                            self.display_manager.show_listening_status()
                        return
                    else:
                        self.logger.error("恢复麦克风监控失败")
                
                self.logger.warning(f"重连尝试 {attempt + 1}/{max_retries} 失败")
                
                if attempt < max_retries - 1:
                    # 询问用户是否继续尝试
                    if self.display_manager:
                        choice = self.display_manager.prompt_user_choice(
                            "重连失败，是否继续尝试？",
                            ["继续尝试", "退出程序"]
                        )
                        
                        if choice != 0:  # 用户选择退出
                            self.logger.info("用户选择退出程序")
                            self.shutdown()
                            return
                    
                    time.sleep(2)  # 等待2秒后重试
            
            # 所有重连尝试都失败
            if self.display_manager:
                self.display_manager.show_error("无法重新连接到服务器", "连接错误")
                choice = self.display_manager.prompt_user_choice(
                    "重连失败，是否退出程序？",
                    ["退出程序", "继续尝试"]
                )
                
                if choice == 0:  # 用户选择退出
                    self.shutdown()
                else:  # 用户选择继续尝试
                    self._handle_reconnection()  # 递归重试
            
        except Exception as e:
            self.logger.error(f"处理重连失败: {e}")
            if self.display_manager:
                self.display_manager.show_error(f"重连处理失败: {e}", "系统错误")
    
    def shutdown(self) -> None:
        """关闭应用程序"""
        try:
            self.logger.info("正在关闭应用程序...")
            self._running = False
            self.audio_processing_active = False
            self.is_listening = False
            
            # 停止所有处理线程
            if self.thread_coordinator:
                self.thread_coordinator.stop_all_threads(timeout=10.0)
                self.thread_coordinator.cleanup()
            
            # 停止语音处理（只在完全关闭时才停止）
            if self.whisper_engine:
                self.whisper_engine.stop_async_processing()
            
            # 停止音频录制和清理音频管理器
            if self.audio_manager:
                self.audio_manager.stop_recording()
                self.audio_manager.cleanup()
            
            # 断开连接
            if self.connection_manager:
                self.connection_manager.disconnect()
            
            # 停止显示更新
            if self.display_manager:
                self.display_manager.stop_real_time_display()
                self.display_manager.cleanup()
            
            # 清理队列系统
            if self.queue_system:
                self.queue_system.shutdown()
            
            # 清理TTS流式播放管理器
            if self.tts_queue_manager:
                self.tts_queue_manager.cleanup()
            
            # 清理API日志记录器
            if self.api_logger:
                self.api_logger.cleanup()
            
            self.logger.info("应用程序已关闭")
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"关闭应用程序时出错: {e}")
            else:
                print(f"关闭应用程序时出错: {e}")
    
    def pause_microphone_monitoring(self):
        """暂停麦克风监控（重连时使用）"""
        try:
            self.logger.info("暂停麦克风监控")
            self.is_listening = False
            self.audio_processing_active = False
            
            if self.audio_manager and self.audio_manager.is_recording:
                self.audio_manager.stop_recording()
                self.logger.info("麦克风录制已暂停")
                
        except Exception as e:
            self.logger.error(f"暂停麦克风监控失败: {e}")
    
    def resume_microphone_monitoring(self):
        """恢复麦克风监控（重连成功后使用）"""
        try:
            self.logger.info("恢复麦克风监控")
            
            if self.audio_manager and not self.audio_manager.is_recording:
                if self.audio_manager.start_recording():
                    self.is_listening = True
                    self.audio_processing_active = True
                    self.logger.info("麦克风监控已恢复")
                    return True
                else:
                    self.logger.error("恢复麦克风录制失败")
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"恢复麦克风监控失败: {e}")
            return False
    
    def handle_user_input(self) -> None:
        """处理用户输入"""
        # 这个方法在当前实现中主要通过显示管理器的交互界面处理
        # 可以在这里添加额外的用户输入处理逻辑
        pass
    
    def emergency_stop_tts(self) -> bool:
        """紧急停止TTS播放"""
        try:
            if self.tts_queue_manager:
                success = self.tts_queue_manager.emergency_stop()
                if success:
                    self.logger.info("TTS播放已紧急停止")
                    return True
                else:
                    self.logger.error("TTS紧急停止失败")
                    return False
            return True
        except Exception as e:
            self.logger.error(f"TTS紧急停止异常: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取应用程序状态
        
        Returns:
            应用程序状态信息
        """
        status = {
            'initialized': self._initialized,
            'running': self._running,
            'listening': self.is_listening,
            'processing': self.is_processing,
            'audio_processing_active': self.audio_processing_active,
            'selected_device': self.selected_device.name if self.selected_device else None,
            'connection_status': self.connection_manager.get_connection_status().value if self.connection_manager else 'unknown',
            'components': {
                'audio_manager': self.audio_manager is not None,
                'connection_manager': self.connection_manager is not None,
                'display_manager': self.display_manager is not None,
                'queue_system': self.queue_system is not None,
                'vad_system': self.vad_system is not None,
                'whisper_engine': self.whisper_engine is not None,
                'error_handler': self.error_handler is not None,
                'thread_coordinator': self.thread_coordinator is not None,
                'language_filter': self.language_filter is not None,
                'tts_queue_manager': self.tts_queue_manager is not None,
                'api_logger': self.api_logger is not None
            }
        }
        
        # 添加线程状态信息
        if self.thread_coordinator:
            status['threads'] = self.thread_coordinator.get_all_thread_status()
            status['threads_healthy'] = self.thread_coordinator.is_healthy()
        
        # 添加TTS队列状态信息
        if self.tts_queue_manager:
            status['tts_queue'] = self.tts_queue_manager.get_queue_status()
        
        # 添加API日志状态信息
        if self.api_logger:
            status['api_logging'] = self.api_logger.get_statistics()
        
        return status


def main():
    """主函数"""
    try:
        # 创建并启动CLI语音客户端
        client = CLIVoiceClient()
        client.start_application()
        
    except Exception as e:
        print(f"启动失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()