"""
用户交互流程管理器

实现启动时的设备选择流程、连接失败时的用户选择和完整的对话循环流程。
"""

import time
import threading
from typing import List, Optional, Callable, Dict, Any
from enum import Enum

from .manager import DisplayManager, DisplayState
from ..config.models import ConnectionConfig, AudioConfig
from ..audio.manager import AudioManager, AudioDevice, AudioLevel
from ..connection.manager import ConnectionManager, ConnectionStatus, ServerResponse
from ..utils.logging import get_logger


class InteractionState(Enum):
    """交互状态枚举"""
    STARTUP = "startup"
    DEVICE_SELECTION = "device_selection"
    CONNECTION_SETUP = "connection_setup"
    CONNECTION_RETRY = "connection_retry"
    CONVERSATION_LOOP = "conversation_loop"
    ERROR_HANDLING = "error_handling"
    SHUTDOWN = "shutdown"


class InteractionFlow:
    """
    用户交互流程管理器
    
    协调显示管理器、音频管理器和连接管理器，实现完整的用户交互流程。
    """
    
    def __init__(self, 
                 display_manager: DisplayManager,
                 audio_manager: AudioManager,
                 connection_manager: ConnectionManager):
        """
        初始化交互流程管理器
        
        Args:
            display_manager: 显示管理器
            audio_manager: 音频管理器
            connection_manager: 连接管理器
        """
        self.display = display_manager
        self.audio = audio_manager
        self.connection = connection_manager
        self.logger = get_logger(__name__)
        
        # 交互状态
        self.current_state = InteractionState.STARTUP
        self.is_running = False
        self.shutdown_requested = False
        
        # 设备和连接信息
        self.available_devices: List[AudioDevice] = []
        self.selected_device: Optional[AudioDevice] = None
        self.connection_attempts = 0
        self.max_connection_attempts = 3
        
        # 对话循环控制
        self.conversation_active = False
        self.last_recognition_time = 0
        self.recognition_timeout = 30  # 30秒无识别结果超时
        
        # 回调函数
        self.audio_level_callback: Optional[Callable[[AudioLevel], None]] = None
        self.recognition_callback: Optional[Callable[[str], None]] = None
        self.response_callback: Optional[Callable[[ServerResponse], None]] = None
        
        # 设置回调
        self._setup_callbacks()
    
    def _setup_callbacks(self):
        """设置各组件的回调函数"""
        # 音频级别回调
        self.audio.set_level_callback(self._on_audio_level_update)
        
        # 连接状态回调
        self.connection.set_status_callback(self._on_connection_status_change)
        
        # 服务器响应回调
        self.connection.set_response_callback(self._on_server_response)
    
    def start_interaction_flow(self) -> bool:
        """
        启动完整的用户交互流程
        
        Returns:
            是否成功启动
        """
        try:
            self.is_running = True
            self.shutdown_requested = False
            
            self.logger.info("启动用户交互流程")
            
            # 1. 显示启动屏幕
            if not self._handle_startup():
                return False
            
            # 2. 设备选择流程
            if not self._handle_device_selection():
                return False
            
            # 3. 连接设置流程
            if not self._handle_connection_setup():
                return False
            
            # 4. 进入对话循环
            self._handle_conversation_loop()
            
            return True
        
        except KeyboardInterrupt:
            self.logger.info("用户中断交互流程")
            self._handle_shutdown()
            return False
        
        except Exception as e:
            self.logger.error(f"交互流程错误: {e}")
            self.display.show_error(f"交互流程发生错误: {e}", "系统错误")
            return False
    
    def _handle_startup(self) -> bool:
        """
        处理启动流程
        
        Returns:
            是否成功
        """
        try:
            self.current_state = InteractionState.STARTUP
            
            # 显示启动屏幕
            self.display.show_startup_screen()
            
            # 等待一下让用户看到启动信息
            time.sleep(2)
            
            self.logger.info("启动流程完成")
            return True
        
        except Exception as e:
            self.logger.error(f"启动流程错误: {e}")
            return False
    
    def _handle_device_selection(self) -> bool:
        """
        处理设备选择流程
        
        Returns:
            是否成功选择设备
        """
        try:
            self.current_state = InteractionState.DEVICE_SELECTION
            
            # 扫描音频设备
            self.display.show_connection_status(ConnectionStatus.DISCONNECTED, "正在扫描音频设备...")
            self.available_devices = self.audio.list_audio_devices()
            
            if not self.available_devices:
                self.display.show_error("未检测到可用的音频输入设备", "设备错误")
                return False
            
            # 显示设备选择界面
            device_index = self.display.show_device_selection(self.available_devices)
            
            if device_index == -1:
                self.logger.info("用户取消设备选择")
                return False
            
            # 选择设备
            selected_device = self.available_devices[device_index]
            if not self.audio.select_device(selected_device.index):
                self.display.show_error(f"无法初始化设备: {selected_device.name}", "设备错误")
                
                # 提供重试选项
                retry_options = ["重新选择设备", "退出程序"]
                choice = self.display.prompt_user_choice("设备初始化失败", retry_options)
                
                if choice == 0:  # 重新选择
                    return self._handle_device_selection()
                else:
                    return False
            
            self.selected_device = selected_device
            self.logger.info(f"成功选择设备: {selected_device.name}")
            return True
        
        except Exception as e:
            self.logger.error(f"设备选择流程错误: {e}")
            self.display.show_error(f"设备选择过程中发生错误: {e}", "设备错误")
            return False
    
    def _handle_connection_setup(self) -> bool:
        """
        处理连接设置流程
        
        Returns:
            是否成功建立连接
        """
        try:
            self.current_state = InteractionState.CONNECTION_SETUP
            self.connection_attempts = 0
            
            while self.connection_attempts < self.max_connection_attempts:
                self.connection_attempts += 1
                
                # 显示连接状态
                self.display.show_connection_status(
                    ConnectionStatus.CONNECTING, 
                    f"尝试连接服务器 (第 {self.connection_attempts} 次)..."
                )
                
                # 尝试连接
                if self.connection.connect():
                    self.display.show_connection_status(ConnectionStatus.CONNECTED, "连接成功")
                    self.logger.info("服务器连接成功")
                    return True
                
                # 连接失败处理
                if self.connection_attempts < self.max_connection_attempts:
                    self.display.show_connection_status(
                        ConnectionStatus.ERROR, 
                        f"连接失败，{5}秒后重试..."
                    )
                    time.sleep(5)
                else:
                    # 达到最大重试次数
                    return self._handle_connection_failure()
            
            return False
        
        except Exception as e:
            self.logger.error(f"连接设置流程错误: {e}")
            self.display.show_error(f"连接过程中发生错误: {e}", "连接错误")
            return False
    
    def _handle_connection_failure(self) -> bool:
        """
        处理连接失败情况
        
        Returns:
            是否继续尝试或退出
        """
        try:
            self.current_state = InteractionState.CONNECTION_RETRY
            
            self.display.show_error("无法连接到服务器", "连接错误")
            
            # 提供用户选择
            retry_options = [
                "继续尝试连接",
                "修改连接配置",
                "退出程序"
            ]
            
            choice = self.display.prompt_user_choice("连接失败，请选择操作", retry_options)
            
            if choice == 0:  # 继续尝试连接
                self.connection_attempts = 0  # 重置计数器
                return self._handle_connection_setup()
            
            elif choice == 1:  # 修改连接配置
                self.display.show_error("配置修改功能暂未实现", "功能提示")
                return self._handle_connection_failure()  # 重新显示选项
            
            else:  # 退出程序
                self.logger.info("用户选择退出程序")
                return False
        
        except Exception as e:
            self.logger.error(f"连接失败处理错误: {e}")
            return False
    
    def _handle_conversation_loop(self) -> None:
        """处理完整的对话循环流程"""
        try:
            self.current_state = InteractionState.CONVERSATION_LOOP
            self.conversation_active = True
            
            # 启动音频录制
            if not self.audio.start_recording():
                self.display.show_error("无法启动音频录制", "音频错误")
                return
            
            # 显示监听状态
            self.display.show_listening_status()
            
            # 启动实时显示更新
            self.display.start_real_time_display()
            
            self.logger.info("进入对话循环")
            
            # 主对话循环
            while self.conversation_active and not self.shutdown_requested:
                try:
                    # 检查连接状态
                    if not self.connection.is_connected():
                        self.display.show_error("连接已断开", "连接错误")
                        
                        # 尝试重连
                        if self._handle_reconnection():
                            continue
                        else:
                            break
                    
                    # 检查是否有服务器响应
                    response = self.connection.receive_response()
                    if response:
                        self._process_server_response(response)
                    
                    # 短暂休眠避免CPU占用过高
                    time.sleep(0.1)
                
                except KeyboardInterrupt:
                    self.logger.info("用户中断对话循环")
                    break
                
                except Exception as e:
                    self.logger.error(f"对话循环错误: {e}")
                    self.display.show_error(f"对话过程中发生错误: {e}", "系统错误")
                    time.sleep(1)  # 错误后短暂暂停
            
            # 清理资源
            self._cleanup_conversation()
        
        except Exception as e:
            self.logger.error(f"对话循环处理错误: {e}")
            self.display.show_error(f"对话循环发生严重错误: {e}", "系统错误")
    
    def _handle_reconnection(self) -> bool:
        """
        处理重连逻辑
        
        Returns:
            是否重连成功
        """
        try:
            reconnect_options = [
                "尝试重新连接",
                "退出程序"
            ]
            
            choice = self.display.prompt_user_choice("连接已断开", reconnect_options)
            
            if choice == 0:  # 尝试重连
                self.connection_attempts = 0
                return self._handle_connection_setup()
            else:
                return False
        
        except Exception as e:
            self.logger.error(f"重连处理错误: {e}")
            return False
    
    def _cleanup_conversation(self) -> None:
        """清理对话相关资源"""
        try:
            # 停止音频录制
            if self.audio.is_recording:
                self.audio.stop_recording()
            
            # 停止实时显示更新
            self.display.stop_real_time_display()
            
            self.conversation_active = False
            self.logger.info("对话资源清理完成")
        
        except Exception as e:
            self.logger.error(f"对话资源清理错误: {e}")
    
    def _process_server_response(self, response: ServerResponse) -> None:
        """
        处理服务器响应
        
        Args:
            response: 服务器响应
        """
        try:
            if response.error:
                self.display.show_error(response.text, "服务器错误")
                return
            
            # 显示文本响应
            self.display.show_server_response(response.text, response.has_audio)
            
            # 播放音频响应
            if response.has_audio and response.audio_data:
                self.audio.play_audio_async(response.audio_data, response.sample_rate)
            
            self.logger.info(f"处理服务器响应: {response.text[:50]}...")
        
        except Exception as e:
            self.logger.error(f"处理服务器响应错误: {e}")
            self.display.show_error(f"处理响应时发生错误: {e}", "响应处理错误")
    
    def _on_audio_level_update(self, level: AudioLevel) -> None:
        """
        音频级别更新回调
        
        Args:
            level: 音频级别信息
        """
        try:
            # 更新显示管理器的音频级别
            if self.current_state == InteractionState.CONVERSATION_LOOP:
                # 显示管理器会在实时更新循环中处理音频级别显示
                pass
            
            # 如果有外部回调，调用它
            if self.audio_level_callback:
                self.audio_level_callback(level)
        
        except Exception as e:
            self.logger.error(f"音频级别更新回调错误: {e}")
    
    def _on_connection_status_change(self, status: ConnectionStatus) -> None:
        """
        连接状态变化回调
        
        Args:
            status: 新的连接状态
        """
        try:
            # 更新显示
            if self.current_state in [InteractionState.CONNECTION_SETUP, InteractionState.CONVERSATION_LOOP]:
                status_messages = {
                    ConnectionStatus.CONNECTING: "正在连接...",
                    ConnectionStatus.CONNECTED: "连接成功",
                    ConnectionStatus.DISCONNECTED: "连接已断开",
                    ConnectionStatus.ERROR: "连接错误",
                    ConnectionStatus.RECONNECTING: "正在重连..."
                }
                
                message = status_messages.get(status, "")
                self.display.show_connection_status(status, message)
        
        except Exception as e:
            self.logger.error(f"连接状态变化回调错误: {e}")
    
    def _on_server_response(self, response: ServerResponse) -> None:
        """
        服务器响应回调
        
        Args:
            response: 服务器响应
        """
        try:
            # 响应会在主循环中处理，这里只记录日志
            self.logger.debug(f"收到服务器响应: {response.text[:50]}...")
            
            # 如果有外部回调，调用它
            if self.response_callback:
                self.response_callback(response)
        
        except Exception as e:
            self.logger.error(f"服务器响应回调错误: {e}")
    
    def send_text_to_server(self, text: str) -> bool:
        """
        发送文本到服务器
        
        Args:
            text: 要发送的文本
            
        Returns:
            是否发送成功
        """
        try:
            if not self.connection.is_connected():
                self.display.show_error("未连接到服务器", "连接错误")
                return False
            
            # 显示识别结果
            self.display.show_recognition_result(text)
            
            # 发送到服务器
            if self.connection.send_text(text):
                # 显示等待响应状态
                self.display.show_waiting_response()
                self.last_recognition_time = time.time()
                return True
            else:
                self.display.show_error("发送消息失败", "发送错误")
                return False
        
        except Exception as e:
            self.logger.error(f"发送文本错误: {e}")
            self.display.show_error(f"发送文本时发生错误: {e}", "发送错误")
            return False
    
    def _handle_shutdown(self) -> None:
        """处理关闭流程"""
        try:
            self.current_state = InteractionState.SHUTDOWN
            self.shutdown_requested = True
            self.conversation_active = False
            
            self.display.show_connection_status(ConnectionStatus.DISCONNECTED, "正在关闭...")
            
            # 清理对话资源
            self._cleanup_conversation()
            
            # 断开连接
            if self.connection.is_connected():
                self.connection.disconnect()
            
            self.is_running = False
            self.logger.info("交互流程关闭完成")
        
        except Exception as e:
            self.logger.error(f"关闭流程错误: {e}")
    
    def stop_interaction_flow(self) -> None:
        """停止交互流程"""
        self._handle_shutdown()
    
    def set_audio_level_callback(self, callback: Callable[[AudioLevel], None]) -> None:
        """设置音频级别回调"""
        self.audio_level_callback = callback
    
    def set_recognition_callback(self, callback: Callable[[str], None]) -> None:
        """设置语音识别回调"""
        self.recognition_callback = callback
    
    def set_response_callback(self, callback: Callable[[ServerResponse], None]) -> None:
        """设置服务器响应回调"""
        self.response_callback = callback
    
    def get_current_state(self) -> InteractionState:
        """获取当前交互状态"""
        return self.current_state
    
    def is_conversation_active(self) -> bool:
        """检查对话是否活跃"""
        return self.conversation_active
    
    def get_selected_device(self) -> Optional[AudioDevice]:
        """获取选择的设备"""
        return self.selected_device
    
    def get_connection_attempts(self) -> int:
        """获取连接尝试次数"""
        return self.connection_attempts