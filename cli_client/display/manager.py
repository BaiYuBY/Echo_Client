"""
显示管理器

负责命令行界面显示逻辑、实时状态更新显示和用户交互选择界面。
"""

import os
import sys
import time
import threading
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass
from enum import Enum

from ..config.models import DisplayConfig
from ..audio.manager import AudioDevice, AudioLevel
from ..connection.manager import ConnectionStatus, ServerResponse
from ..utils.logging import get_logger


class DisplayState(Enum):
    """显示状态枚举"""
    STARTUP = "startup"
    DEVICE_SELECTION = "device_selection"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    LISTENING = "listening"
    RECOGNIZING = "recognizing"
    WAITING_RESPONSE = "waiting_response"
    PLAYING_AUDIO = "playing_audio"
    ERROR = "error"


@dataclass
class DisplayContext:
    """显示上下文信息"""
    current_state: DisplayState
    selected_device: Optional[AudioDevice] = None
    connection_status: ConnectionStatus = ConnectionStatus.DISCONNECTED
    audio_level: Optional[AudioLevel] = None
    last_recognition: str = ""
    last_response: str = ""
    error_message: str = ""
    timestamp: float = 0.0


class DisplayManager:
    """
    显示管理器
    
    负责命令行界面的所有显示逻辑，包括设备选择、状态显示、用户交互等。
    """
    
    def __init__(self, config: DisplayConfig):
        """
        初始化显示管理器
        
        Args:
            config: 显示配置
        """
        self.config = config
        self.logger = get_logger(__name__)
        
        # 显示状态
        self.context = DisplayContext(current_state=DisplayState.STARTUP)
        self.display_lock = threading.Lock()
        
        # 更新线程
        self.update_thread = None
        self.stop_update = threading.Event()
        
        # 颜色支持
        self.colors_enabled = config.color_enabled and self._check_color_support()
        
        # 显示缓存
        self.last_display_content = ""
        self.display_lines = 0
        
        # 初始化终端
        self._initialize_terminal()
    
    def _check_color_support(self) -> bool:
        """检查终端是否支持颜色"""
        try:
            # 检查环境变量
            if os.getenv('NO_COLOR'):
                return False
            
            # 检查终端类型
            term = os.getenv('TERM', '').lower()
            if 'color' in term or 'xterm' in term or 'screen' in term:
                return True
            
            # Windows系统检查
            if sys.platform == 'win32':
                try:
                    import colorama
                    colorama.init()
                    return True
                except ImportError:
                    return False
            
            return True
        except Exception:
            return False
    
    def _initialize_terminal(self):
        """初始化终端设置"""
        try:
            # Windows系统初始化colorama
            if sys.platform == 'win32' and self.colors_enabled:
                try:
                    import colorama
                    colorama.init(autoreset=True)
                except ImportError:
                    self.colors_enabled = False
            
            # 清屏
            self._clear_screen()
            
            self.logger.info(f"终端初始化完成，颜色支持: {self.colors_enabled}")
        
        except Exception as e:
            self.logger.error(f"终端初始化失败: {e}")
    
    def _clear_screen(self):
        """清屏"""
        try:
            if sys.platform == 'win32':
                os.system('cls')
            else:
                os.system('clear')
        except Exception:
            # 如果系统命令失败，使用ANSI转义序列
            print('\033[2J\033[H', end='')
    
    def _color_text(self, text: str, color: str = "", style: str = "") -> str:
        """
        为文本添加颜色和样式
        
        Args:
            text: 文本内容
            color: 颜色代码
            style: 样式代码
            
        Returns:
            格式化后的文本
        """
        if not self.colors_enabled:
            return text
        
        # ANSI颜色代码
        colors = {
            'red': '\033[31m',
            'green': '\033[32m',
            'yellow': '\033[33m',
            'blue': '\033[34m',
            'magenta': '\033[35m',
            'cyan': '\033[36m',
            'white': '\033[37m',
            'bright_red': '\033[91m',
            'bright_green': '\033[92m',
            'bright_yellow': '\033[93m',
            'bright_blue': '\033[94m',
            'bright_magenta': '\033[95m',
            'bright_cyan': '\033[96m'
        }
        
        styles = {
            'bold': '\033[1m',
            'dim': '\033[2m',
            'underline': '\033[4m',
            'blink': '\033[5m',
            'reverse': '\033[7m'
        }
        
        reset = '\033[0m'
        
        formatted_text = text
        if color and color in colors:
            formatted_text = colors[color] + formatted_text
        if style and style in styles:
            formatted_text = styles[style] + formatted_text
        
        if color or style:
            formatted_text += reset
        
        return formatted_text
    
    def show_startup_screen(self) -> None:
        """显示启动屏幕"""
        with self.display_lock:
            self.context.current_state = DisplayState.STARTUP
            self.context.timestamp = time.time()
        
        self._clear_screen()
        
        # 显示标题
        title = "CLI Voice Client"
        subtitle = "语音交互客户端"
        
        print(self._color_text("=" * 60, "cyan", "bold"))
        print(self._color_text(f"{title:^60}", "bright_cyan", "bold"))
        print(self._color_text(f"{subtitle:^60}", "cyan"))
        print(self._color_text("=" * 60, "cyan", "bold"))
        print()
        
        # 显示版本信息
        print(self._color_text("版本: 1.0.0", "white"))
        print(self._color_text("正在初始化系统...", "yellow"))
        print()
        
        self.logger.info("显示启动屏幕")
    
    def show_device_selection(self, devices: List[AudioDevice]) -> int:
        """
        显示设备选择界面
        
        Args:
            devices: 可用设备列表
            
        Returns:
            用户选择的设备索引，-1表示取消
        """
        with self.display_lock:
            self.context.current_state = DisplayState.DEVICE_SELECTION
            self.context.timestamp = time.time()
        
        if not devices:
            print(self._color_text("错误: 未检测到可用的音频输入设备", "red", "bold"))
            print(self._color_text("请检查麦克风连接并重试", "yellow"))
            return -1
        
        print(self._color_text("\n音频设备选择", "bright_blue", "bold"))
        print(self._color_text("-" * 40, "blue"))
        
        # 显示设备列表
        for i, device in enumerate(devices):
            device_info = f"{i + 1}. {device.name}"
            if device.is_default:
                device_info += self._color_text(" (默认)", "green")
            
            device_info += f" - {device.max_input_channels}声道, {device.default_sample_rate}Hz"
            print(device_info)
        
        print()
        
        # 获取用户选择
        while True:
            try:
                choice_text = self._color_text("请选择设备 (1-{}) 或输入 0 取消: ".format(len(devices)), "cyan")
                choice = input(choice_text).strip()
                
                if choice == '0':
                    return -1
                
                device_index = int(choice) - 1
                if 0 <= device_index < len(devices):
                    selected_device = devices[device_index]
                    print(self._color_text(f"已选择: {selected_device.name}", "green"))
                    
                    with self.display_lock:
                        self.context.selected_device = selected_device
                    
                    return device_index
                else:
                    print(self._color_text("无效选择，请重试", "red"))
            
            except ValueError:
                print(self._color_text("请输入有效数字", "red"))
            except KeyboardInterrupt:
                print(self._color_text("\n用户取消操作", "yellow"))
                return -1
            except Exception as e:
                self.logger.error(f"设备选择错误: {e}")
                print(self._color_text("选择设备时发生错误，请重试", "red"))
    
    def show_connection_status(self, status: ConnectionStatus, message: str = "") -> None:
        """
        显示连接状态
        
        Args:
            status: 连接状态
            message: 附加消息
        """
        with self.display_lock:
            self.context.connection_status = status
            self.context.timestamp = time.time()
        
        status_colors = {
            ConnectionStatus.DISCONNECTED: "red",
            ConnectionStatus.CONNECTING: "yellow",
            ConnectionStatus.CONNECTED: "green",
            ConnectionStatus.RECONNECTING: "yellow",
            ConnectionStatus.ERROR: "red"
        }
        
        status_text = {
            ConnectionStatus.DISCONNECTED: "未连接",
            ConnectionStatus.CONNECTING: "连接中...",
            ConnectionStatus.CONNECTED: "已连接",
            ConnectionStatus.RECONNECTING: "重连中...",
            ConnectionStatus.ERROR: "连接错误"
        }
        
        color = status_colors.get(status, "white")
        text = status_text.get(status, status.value)
        
        print(self._color_text(f"\n连接状态: {text}", color, "bold"))
        if message:
            print(self._color_text(f"详情: {message}", "white"))
        
        self.logger.info(f"显示连接状态: {status.value}")
    
    def show_audio_level(self, level: AudioLevel) -> None:
        """
        显示音频级别
        
        Args:
            level: 音频级别信息
        """
        if not self.config.show_audio_level:
            return
        
        with self.display_lock:
            self.context.audio_level = level
        
        # 创建音量条
        bar_length = 30
        filled_length = int(bar_length * level.current_level)
        bar = "█" * filled_length + "░" * (bar_length - filled_length)
        
        # 选择颜色
        if level.current_level > 0.7:
            color = "red"
        elif level.current_level > 0.4:
            color = "yellow"
        else:
            color = "green"
        
        # 显示状态
        status_text = "🎤 说话中" if level.is_speaking else "🎤 监听中"
        
        # 使用回车符实现同行更新
        level_display = f"\r{status_text} [{self._color_text(bar, color)}] {level.current_level:.2f}"
        print(level_display, end='', flush=True)
    
    def show_recognition_result(self, text: str) -> None:
        """
        显示语音识别结果
        
        Args:
            text: 识别的文本
        """
        with self.display_lock:
            self.context.current_state = DisplayState.RECOGNIZING
            self.context.last_recognition = text
            self.context.timestamp = time.time()
        
        print(f"\n{self._color_text('识别结果:', 'bright_blue', 'bold')} {text}")
        print(self._color_text("正在发送到服务器...", "yellow"))
        
        self.logger.info(f"显示识别结果: {text[:50]}...")
    
    def show_server_response(self, response: str, has_audio: bool = False) -> None:
        """
        显示服务器响应
        
        Args:
            response: 响应文本
            has_audio: 是否包含音频
        """
        with self.display_lock:
            self.context.current_state = DisplayState.PLAYING_AUDIO if has_audio else DisplayState.CONNECTED
            self.context.last_response = response
            self.context.timestamp = time.time()
        
        print(f"\n{self._color_text('AI回复:', 'bright_green', 'bold')} {response}")
        
        if has_audio:
            print(self._color_text("🔊 正在播放音频回复...", "cyan"))
        
        print(self._color_text("-" * 60, "white"))
        print(self._color_text("继续说话或按 Ctrl+C 退出", "cyan"))
        
        self.logger.info(f"显示服务器响应: {response[:50]}...")
    
    def show_error(self, error: str, error_type: str = "一般错误") -> None:
        """
        显示错误信息
        
        Args:
            error: 错误信息
            error_type: 错误类型
        """
        with self.display_lock:
            self.context.current_state = DisplayState.ERROR
            self.context.error_message = error
            self.context.timestamp = time.time()
        
        print(f"\n{self._color_text('错误', 'red', 'bold')} [{error_type}]: {error}")
        
        self.logger.error(f"显示错误: {error_type} - {error}")
    
    def prompt_user_choice(self, message: str, options: List[str]) -> int:
        """
        提示用户选择
        
        Args:
            message: 提示消息
            options: 选项列表
            
        Returns:
            用户选择的选项索引，-1表示取消
        """
        print(f"\n{self._color_text(message, 'bright_yellow', 'bold')}")
        
        # 显示选项
        for i, option in enumerate(options):
            print(f"{i + 1}. {option}")
        
        print()
        
        while True:
            try:
                choice_text = self._color_text(f"请选择 (1-{len(options)}) 或输入 0 取消: ", "cyan")
                choice = input(choice_text).strip()
                
                if choice == '0':
                    return -1
                
                option_index = int(choice) - 1
                if 0 <= option_index < len(options):
                    selected_option = options[option_index]
                    print(self._color_text(f"已选择: {selected_option}", "green"))
                    return option_index
                else:
                    print(self._color_text("无效选择，请重试", "red"))
            
            except ValueError:
                print(self._color_text("请输入有效数字", "red"))
            except KeyboardInterrupt:
                print(self._color_text("\n用户取消操作", "yellow"))
                return -1
            except Exception as e:
                self.logger.error(f"用户选择错误: {e}")
                print(self._color_text("选择时发生错误，请重试", "red"))
    
    def show_listening_status(self) -> None:
        """显示监听状态"""
        with self.display_lock:
            self.context.current_state = DisplayState.LISTENING
            self.context.timestamp = time.time()
        
        print(f"\n{self._color_text('系统就绪', 'bright_green', 'bold')}")
        print(self._color_text("🎤 正在监听语音输入...", "green"))
        print(self._color_text("说话时音量条会显示在下方", "white"))
        print()
    
    def show_waiting_response(self) -> None:
        """显示等待响应状态"""
        with self.display_lock:
            self.context.current_state = DisplayState.WAITING_RESPONSE
            self.context.timestamp = time.time()
        
        print(self._color_text("⏳ 等待AI回复...", "yellow"))
    
    def start_real_time_display(self) -> None:
        """启动实时显示更新"""
        if self.update_thread and self.update_thread.is_alive():
            return
        
        self.stop_update.clear()
        self.update_thread = threading.Thread(target=self._update_display_loop)
        self.update_thread.daemon = True
        self.update_thread.start()
        
        self.logger.info("启动实时显示更新")
    
    def stop_real_time_display(self) -> None:
        """停止实时显示更新"""
        self.stop_update.set()
        if self.update_thread and self.update_thread.is_alive():
            self.update_thread.join(timeout=2)
        
        self.logger.info("停止实时显示更新")
    
    def _update_display_loop(self) -> None:
        """显示更新循环"""
        while not self.stop_update.is_set():
            try:
                # 根据当前状态更新显示
                with self.display_lock:
                    current_state = self.context.current_state
                    audio_level = self.context.audio_level
                
                # 只在监听状态下更新音频级别显示
                if (current_state == DisplayState.LISTENING and 
                    audio_level and 
                    self.config.show_audio_level):
                    
                    self.show_audio_level(audio_level)
                
                # 按配置的间隔更新
                time.sleep(self.config.update_interval)
            
            except Exception as e:
                self.logger.error(f"显示更新循环错误: {e}")
                time.sleep(1)  # 错误时延长间隔
    
    def get_display_context(self) -> DisplayContext:
        """
        获取当前显示上下文
        
        Returns:
            显示上下文信息
        """
        with self.display_lock:
            return DisplayContext(
                current_state=self.context.current_state,
                selected_device=self.context.selected_device,
                connection_status=self.context.connection_status,
                audio_level=self.context.audio_level,
                last_recognition=self.context.last_recognition,
                last_response=self.context.last_response,
                error_message=self.context.error_message,
                timestamp=self.context.timestamp
            )
    
    def update_config(self, new_config: DisplayConfig) -> None:
        """
        更新显示配置
        
        Args:
            new_config: 新的显示配置
        """
        old_config = self.config
        self.config = new_config
        
        # 如果颜色设置改变，重新检查支持
        if old_config.color_enabled != new_config.color_enabled:
            self.colors_enabled = new_config.color_enabled and self._check_color_support()
        
        self.logger.info("显示配置已更新")
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            self.stop_real_time_display()
            
            # 清屏并显示退出信息
            print(f"\n{self._color_text('正在退出...', 'yellow')}")
            
            self.logger.info("显示管理器资源清理完成")
        
        except Exception as e:
            self.logger.error(f"清理显示管理器资源失败: {e}")
    
    def __del__(self):
        """析构函数"""
        self.cleanup()