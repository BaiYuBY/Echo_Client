"""
连接管理器

适配现有连接管理器，实现WebSocket和SSH连接支持，提供消息发送和接收功能。
基于client/connection/manager.py进行适配和优化。
"""

import asyncio
import json
import logging
import os
import time
import threading
from typing import Optional, Callable, Any, Dict, List
from enum import Enum
from queue import Queue, Empty
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

from ..config.models import ConnectionConfig
from ..utils.error_handler import ConnectionError, AuthenticationError, NetworkError
from .response_handler import ResponseHandler, ProcessedResponse, ResponseType
from ..utils.api_logger import APILogger


class ConnectionStatus(Enum):
    """连接状态枚举"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"


@dataclass
class ServerResponse:
    """服务器响应数据模型"""
    text: str
    audio_data: Optional[bytes] = None
    sample_rate: int = 32000
    has_audio: bool = False
    tts_source: str = "unknown"
    timestamp: float = 0.0
    error: bool = False


class ConnectionManager:
    """
    连接管理器
    
    管理WebSocket和SSH连接，处理消息发送和接收，支持音频数据传输。
    """
    
    def __init__(self, config: ConnectionConfig, api_logger: Optional[APILogger] = None):
        """
        初始化连接管理器
        
        Args:
            config: 连接配置
            api_logger: API日志记录器（可选）
        """
        self.config = config
        self.status = ConnectionStatus.DISCONNECTED
        self.logger = logging.getLogger(__name__)
        self.api_logger = api_logger
        
        # WebSocket相关
        self.websocket = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        
        # 线程池用于处理WebSocket消息（避免阻塞异步监听器）
        self.executor = ThreadPoolExecutor(
            max_workers=20,
            thread_name_prefix="WSMessageHandler"
        )
        
        # SSH相关
        self.ssh_client = None
        self.sftp_client = None
        
        # 连接监控
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_monitoring = threading.Event()
        self._last_heartbeat = 0
        self._heartbeat_interval = 20  # 缩短心跳间隔为20秒
        self._connection_established = False
        self._last_activity = time.time()
        
        # 重连相关
        self._reconnecting = False
        self._reconnect_callback: Optional[Callable[[bool], None]] = None
        
        # 数据队列
        self._outgoing_queue = Queue(maxsize=100)
        self._incoming_queue = Queue(maxsize=50)
        
        # 回调函数
        self._status_callback: Optional[Callable[[ConnectionStatus], None]] = None
        self._response_callback: Optional[Callable[[ServerResponse], None]] = None
        
        # 响应处理器
        self._response_handler = ResponseHandler()
        self._response_handler.set_text_callback(self._handle_text_response)
        self._response_handler.set_audio_callback(self._handle_audio_response)
        self._response_handler.set_error_callback(self._handle_error_response)
        self._response_handler.set_status_callback(self._handle_status_response)
        self._response_handler.set_request_accepted_callback(self._handle_request_accepted)
        self._response_handler.set_stream_completed_callback(self._handle_stream_completed)
        
        # 音频块重组
        self._audio_chunks: Dict[str, Dict] = {}
        
    def set_status_callback(self, callback: Callable[[ConnectionStatus], None]):
        """设置连接状态变化回调"""
        self._status_callback = callback
        
    def set_response_callback(self, callback: Callable[[ServerResponse], None]):
        """设置服务器响应回调"""
        self._response_callback = callback
        
    def set_reconnect_callback(self, callback: Callable[[bool], None]):
        """设置重连回调函数"""
        self._reconnect_callback = callback
    
    def set_request_accepted_callback(self, callback: Callable[[str], None]):
        """设置请求接受回调函数"""
        self._response_handler._request_accepted_callback = callback
    
    def set_stream_completed_callback(self, callback: Callable[[str], None]):
        """设置流完成回调函数"""
        self._response_handler._stream_completed_callback = callback
        
    def _update_status(self, new_status: ConnectionStatus):
        """更新连接状态并通知回调"""
        if self.status != new_status:
            old_status = self.status
            self.status = new_status
            self.logger.info(f"连接状态变化: {old_status.value} -> {new_status.value}")
            
            if self._status_callback:
                try:
                    self._status_callback(new_status)
                except Exception as e:
                    self.logger.error(f"状态回调错误: {e}")
    
    def is_connected(self) -> bool:
        """
        检查连接是否活跃
        
        Returns:
            bool: 连接是否活跃
        """
        return (self.status == ConnectionStatus.CONNECTED and 
                self._connection_established)
    
    def get_connection_status(self) -> ConnectionStatus:
        """
        获取当前连接状态
        
        Returns:
            ConnectionStatus: 当前连接状态
        """
        return self.status
    
    def connect(self) -> bool:
        """
        建立连接（根据配置选择WebSocket或SSH）
        
        Returns:
            bool: 连接是否成功
        """
        try:
            if self.config.connection_mode == "websocket":
                return self._connect_websocket()
            elif self.config.connection_mode == "ssh":
                return self._connect_ssh()
            else:
                self.logger.error(f"未知的连接模式: {self.config.connection_mode}")
                return False
        except Exception as e:
            self.logger.error(f"连接失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            return False
    
    def _connect_websocket(self) -> bool:
        """建立WebSocket连接"""
        try:
            # 导入websockets（可选依赖）
            try:
                import websockets
            except ImportError:
                self.logger.error("WebSocket连接需要安装websockets库: pip install websockets")
                return False
            
            self._update_status(ConnectionStatus.CONNECTING)
            
            # 启动事件循环
            self._start_event_loop()
            
            # 连接WebSocket服务器
            uri = f"ws://{self.config.hostname}:{self.config.port}"
            self.logger.info(f"连接WebSocket服务器: {uri}")
            
            # 在事件循环中运行连接
            future = asyncio.run_coroutine_threadsafe(
                self._websocket_connect(uri), self._loop
            )
            
            # 等待连接结果
            success = future.result(timeout=self.config.timeout)
            
            if success:
                self._update_status(ConnectionStatus.CONNECTED)
                self._connection_established = True
                self._last_heartbeat = time.time()  # 初始化心跳时间
                self._start_monitoring()
                self.logger.info("WebSocket连接成功")
                return True
            else:
                self._update_status(ConnectionStatus.ERROR)
                return False
                
        except Exception as e:
            self.logger.error(f"WebSocket连接失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            return False
    
    async def _websocket_connect(self, uri: str) -> bool:
        """异步WebSocket连接"""
        try:
            import websockets
            
            # 连接WebSocket，设置较大的消息大小限制
            self.websocket = await websockets.connect(
                uri,
                max_size=10 * 1024 * 1024,  # 10MB限制
                ping_interval=30,
                ping_timeout=60
            )
            
            # 启动消息监听器
            asyncio.create_task(self._websocket_listener())
            
            return True
        except Exception as e:
            self.logger.error(f"WebSocket连接失败: {e}")
            return False
    
    async def _websocket_listener(self):
        """WebSocket消息监听器"""
        try:
            async for message in self.websocket:
                try:
                    data = json.loads(message)
                    # 使用create_task立即创建任务，不等待完成，避免阻塞监听器
                    asyncio.create_task(self._handle_message_async(data))
                except json.JSONDecodeError:
                    self.logger.error(f"无效的JSON消息: {message}")
                except Exception as e:
                    self.logger.error(f"处理WebSocket消息错误: {e}")
        except Exception as e:
            self.logger.error(f"WebSocket监听器错误: {e}")
            self._handle_connection_error()
    
    async def _handle_message_async(self, data: dict):
        """
        异步处理消息（在线程池中执行同步操作）
        
        Args:
            data: 消息数据
        """
        try:
            # 获取当前事件循环
            loop = asyncio.get_event_loop()
            
            # 在线程池中执行同步操作，避免阻塞事件循环
            await loop.run_in_executor(
                self.executor,
                self._sync_handle_message,
                data
            )
            
        except Exception as e:
            self.logger.error(f"消息处理失败: {e}")
    
    def _sync_handle_message(self, data: dict):
        """
        同步处理消息（在线程池线程中执行）
        
        Args:
            data: 消息数据
        """
        try:
            # 记录接收到的消息（同步I/O操作）
            if self.api_logger:
                self.api_logger.log_websocket_message(data, "receive")
            
            # 使用响应处理器处理消息（同步操作）
            processed_response = self._response_handler.process_raw_response(data)
            
            # 如果返回了处理后的响应，则已经通过回调处理了
            if processed_response:
                self.logger.debug(f"响应已处理: {processed_response.response_type.value}")
                
        except Exception as e:
            self.logger.error(f"同步处理消息错误: {e}")
    
    async def _handle_websocket_message(self, data: dict):
        """处理WebSocket消息（已废弃，保留用于兼容性）"""
        # 此方法已被 _handle_message_async 和 _sync_handle_message 替代
        await self._handle_message_async(data)
    
    def _handle_text_response(self, response: ProcessedResponse):
        """处理文本响应"""
        try:
            # 转换为ServerResponse格式
            server_response = ServerResponse(
                text=response.text,
                audio_data=response.audio_data,
                sample_rate=response.sample_rate,
                has_audio=response.has_audio,
                tts_source=response.tts_source,
                timestamp=response.timestamp,
                error=response.error
            )
            
            # 加入队列并通知回调
            self._notify_response(server_response)
            
        except Exception as e:
            self.logger.error(f"处理文本响应错误: {e}")
    
    def _handle_audio_response(self, response: ProcessedResponse):
        """处理音频响应"""
        try:
            # 转换为ServerResponse格式
            server_response = ServerResponse(
                text=response.text,
                audio_data=response.audio_data,
                sample_rate=response.sample_rate,
                has_audio=response.has_audio,
                tts_source=response.tts_source,
                timestamp=response.timestamp,
                error=response.error
            )
            
            # 加入队列并通知回调
            self._notify_response(server_response)
            
        except Exception as e:
            self.logger.error(f"处理音频响应错误: {e}")
    
    def _handle_error_response(self, response: ProcessedResponse):
        """处理错误响应"""
        try:
            # 转换为ServerResponse格式
            server_response = ServerResponse(
                text=response.text,
                error=True,
                timestamp=response.timestamp
            )
            
            # 加入队列并通知回调
            self._notify_response(server_response)
            
        except Exception as e:
            self.logger.error(f"处理错误响应错误: {e}")
    
    def _handle_status_response(self, response: ProcessedResponse):
        """处理状态响应"""
        try:
            # 状态响应通常不需要加入队列，只记录日志
            self.logger.info(f"状态更新: {response.text}")
            
        except Exception as e:
            self.logger.error(f"处理状态响应错误: {e}")
    
    def _handle_request_accepted(self, session_id: str):
        """处理请求接受响应"""
        try:
            self.logger.info(f"请求已接受: session_id={session_id}")
            # 这个回调会被主程序使用
            
        except Exception as e:
            self.logger.error(f"处理请求接受错误: {e}")
    
    def _handle_stream_completed(self, session_id: str):
        """处理流完成响应"""
        try:
            self.logger.info(f"流已完成: session_id={session_id}")
            # 这个回调会被主程序使用
            
        except Exception as e:
            self.logger.error(f"处理流完成错误: {e}")
    
    def _connect_ssh(self) -> bool:
        """建立SSH连接"""
        try:
            # 导入paramiko（可选依赖）
            try:
                import paramiko
            except ImportError:
                self.logger.error("SSH连接需要安装paramiko库: pip install paramiko")
                return False
            
            self._update_status(ConnectionStatus.CONNECTING)
            
            # 创建SSH客户端
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            # 连接参数
            connect_kwargs = {
                'hostname': self.config.hostname,
                'port': self.config.port,
                'timeout': self.config.timeout,
                'banner_timeout': 30,
                'auth_timeout': 30,
                'look_for_keys': True,
                'allow_agent': True
            }
            
            # 添加认证信息（如果配置中有）
            if hasattr(self.config, 'username') and self.config.username:
                connect_kwargs['username'] = self.config.username
            
            if hasattr(self.config, 'password') and self.config.password:
                connect_kwargs['password'] = self.config.password
            
            if hasattr(self.config, 'key_filename') and self.config.key_filename:
                if os.path.exists(self.config.key_filename):
                    connect_kwargs['key_filename'] = self.config.key_filename
            
            # 建立连接
            self.ssh_client.connect(**connect_kwargs)
            
            # 测试连接
            stdin, stdout, stderr = self.ssh_client.exec_command('echo "connection_test"')
            test_result = stdout.read().decode().strip()
            if test_result != "connection_test":
                raise ConnectionError("SSH连接测试失败")
            
            # 创建SFTP客户端（可选）
            try:
                self.sftp_client = self.ssh_client.open_sftp()
            except Exception as e:
                self.logger.warning(f"SFTP不可用: {e}")
            
            self._update_status(ConnectionStatus.CONNECTED)
            self._connection_established = True
            self._last_heartbeat = time.time()  # 初始化心跳时间
            self._start_monitoring()
            
            self.logger.info(f"SSH连接成功: {self.config.hostname}:{self.config.port}")
            return True
            
        except Exception as e:
            self.logger.error(f"SSH连接失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            return False
    
    def _start_event_loop(self):
        """启动异步事件循环"""
        if self._loop_thread and self._loop_thread.is_alive():
            return
        
        loop_ready = threading.Event()
        
        def run_loop():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            loop_ready.set()
            self._loop.run_forever()
        
        self._loop_thread = threading.Thread(target=run_loop)
        self._loop_thread.daemon = True
        self._loop_thread.start()
        
        # 等待循环准备就绪
        if not loop_ready.wait(timeout=5):
            raise RuntimeError("启动事件循环失败")
    
    def send_text(self, text: str, client_id: str = "default") -> bool:
        """
        发送文本消息到服务器
        
        Args:
            text: 要发送的文本
            client_id: 客户端标识符
            
        Returns:
            bool: 发送是否成功
        """
        if not self.is_connected():
            self.logger.error("无法发送文本: 未连接")
            return False
        
        # 更新活动时间
        self._last_activity = time.time()
        
        try:
            if self.config.connection_mode == "websocket":
                return self._send_text_websocket(text, client_id)
            elif self.config.connection_mode == "ssh":
                return self._send_text_ssh(text, client_id)
            else:
                self.logger.error(f"未知连接模式: {self.config.connection_mode}")
                return False
        except Exception as e:
            self.logger.error(f"发送文本失败: {e}")
            return False
    
    def send_emergency_stop(self, session_id: str, stop_all_sessions: bool = False) -> bool:
        """
        发送紧急停止消息到服务器
        
        Args:
            session_id: 要停止的会话ID
            stop_all_sessions: 是否停止所有会话
            
        Returns:
            bool: 发送是否成功
        """
        if not self.is_connected():
            self.logger.error("无法发送紧急停止: 未连接")
            return False
        
        try:
            if self.config.connection_mode == "websocket":
                return self._send_emergency_stop_websocket(session_id, stop_all_sessions)
            elif self.config.connection_mode == "ssh":
                self.logger.warning("SSH模式不支持紧急停止")
                return False
            else:
                self.logger.error(f"未知连接模式: {self.config.connection_mode}")
                return False
        except Exception as e:
            self.logger.error(f"发送紧急停止失败: {e}")
            return False
    
    def _send_text_websocket(self, text: str, client_id: str) -> bool:
        """通过WebSocket发送文本"""
        try:
            message = {
                "type": "text_request",
                "client_id": client_id,
                "text": text,
                "timestamp": time.time()
            }
            
            # 记录发送的消息
            if self.api_logger:
                self.api_logger.log_websocket_message(message, "send")
            
            if self._loop and self.websocket:
                future = asyncio.run_coroutine_threadsafe(
                    self.websocket.send(json.dumps(message)), self._loop
                )
                future.result(timeout=5)
                
                self.logger.debug(f"WebSocket发送文本: {text[:50]}...")
                return True
            else:
                self.logger.error("WebSocket不可用")
                return False
                
        except Exception as e:
            self.logger.error(f"WebSocket发送失败: {e}")
            if "Connection" in str(e) or "Socket" in str(e):
                self._handle_connection_error()
            return False
    
    def _send_emergency_stop_websocket(self, session_id: str, stop_all_sessions: bool) -> bool:
        """通过WebSocket发送紧急停止消息"""
        try:
            message = {
                "type": "emergency_stop",
                "session_id": session_id,
                "data": {
                    "stop_all_sessions": stop_all_sessions,
                    "send_notification": False
                }
            }
            
            # 记录发送的消息
            if self.api_logger:
                self.api_logger.log_websocket_message(message, "send")
            
            if self._loop and self.websocket:
                future = asyncio.run_coroutine_threadsafe(
                    self.websocket.send(json.dumps(message)), self._loop
                )
                future.result(timeout=5)
                
                self.logger.info(f"WebSocket发送紧急停止: session_id={session_id}")
                return True
            else:
                self.logger.error("WebSocket不可用")
                return False
                
        except Exception as e:
            self.logger.error(f"WebSocket发送紧急停止失败: {e}")
            return False
    
    def _send_text_ssh(self, text: str, client_id: str) -> bool:
        """通过SSH发送文本"""
        try:
            if not self.ssh_client or not self.ssh_client.get_transport() or not self.ssh_client.get_transport().is_active():
                self.logger.error("SSH连接不活跃")
                self._handle_connection_error()
                return False
            
            message = {
                'client_id': client_id,
                'text': text,
                'timestamp': time.time(),
                'message_type': 'user_input'
            }
            
            message_json = json.dumps(message)
            
            # 使用简单的echo命令测试（实际实现需要根据服务器接口调整）
            stdin, stdout, stderr = self.ssh_client.exec_command(
                f'echo "消息已接收: {len(text)} 字符"',
                timeout=10
            )
            
            response = stdout.read().decode().strip()
            error_output = stderr.read().decode().strip()
            
            if error_output:
                self.logger.warning(f"SSH命令stderr: {error_output}")
            
            self.logger.info(f"SSH发送文本: {text[:50]}...")
            self.logger.debug(f"SSH响应: {response}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"SSH发送失败: {e}")
            if "Connection" in str(e) or "Transport" in str(e):
                self._handle_connection_error()
            return False
    
    def receive_response(self) -> Optional[ServerResponse]:
        """
        接收服务器响应
        
        Returns:
            ServerResponse: 服务器响应，如果没有响应则返回None
        """
        if not self.is_connected():
            return None
        
        try:
            response_data = self._incoming_queue.get_nowait()
            return response_data
        except Empty:
            return None
        except Exception as e:
            self.logger.error(f"接收响应失败: {e}")
            return None
    
    def _notify_response(self, response: ServerResponse):
        """通知响应回调并加入队列"""
        try:
            # 加入队列
            self._incoming_queue.put_nowait(response)
            
            # 调用回调
            if self._response_callback:
                self._response_callback(response)
                
        except Exception as e:
            self.logger.error(f"通知响应失败: {e}")
    
    def _start_monitoring(self):
        """启动连接监控"""
        if self._monitor_thread and self._monitor_thread.is_alive():
            return
        
        self._stop_monitoring.clear()
        self._monitor_thread = threading.Thread(target=self._monitor_connection)
        self._monitor_thread.daemon = True
        self._monitor_thread.start()
    
    def _monitor_connection(self):
        """监控连接健康状态"""
        while not self._stop_monitoring.is_set():
            try:
                if self.status == ConnectionStatus.CONNECTED and self._connection_established:
                    current_time = time.time()
                    time_since_heartbeat = current_time - self._last_heartbeat
                    
                    # 每20秒发送一次心跳检测
                    if time_since_heartbeat > self._heartbeat_interval:
                        if not self._send_heartbeat():
                            self.logger.warning("心跳失败，连接断开")
                            self._handle_connection_error()
                        else:
                            self._last_heartbeat = current_time
                            self.logger.debug("心跳成功")
                
                # 每5秒检查一次连接状态
                time.sleep(5)
                
            except Exception as e:
                self.logger.error(f"连接监控错误: {e}")
                time.sleep(5)
    
    def _send_heartbeat(self) -> bool:
        """发送心跳检测连接"""
        try:
            if self.config.connection_mode == "websocket" and self.websocket:
                if self._loop:
                    future = asyncio.run_coroutine_threadsafe(
                        self.websocket.ping(), self._loop
                    )
                    try:
                        future.result(timeout=3)
                        return True
                    except Exception:
                        return False
                return False
                
            elif self.config.connection_mode == "ssh" and self.ssh_client:
                transport = self.ssh_client.get_transport()
                if transport and transport.is_active():
                    try:
                        stdin, stdout, stderr = self.ssh_client.exec_command('true', timeout=5)
                        return True
                    except Exception:
                        return False
                return False
            
            return False
            
        except Exception:
            return False
    
    def _handle_connection_error(self):
        """处理连接错误"""
        if self.status == ConnectionStatus.ERROR or self._reconnecting:
            return
        
        self.logger.warning("检测到连接错误，准备重连")
        self._connection_established = False
        self._reconnecting = True
        self._update_status(ConnectionStatus.RECONNECTING)
        
        # 清理连接
        try:
            if self.ssh_client:
                transport = self.ssh_client.get_transport()
                if transport and not transport.is_active():
                    self.ssh_client.close()
                    self.ssh_client = None
            
            if self.sftp_client:
                self.sftp_client.close()
                self.sftp_client = None
                
        except Exception as e:
            self.logger.debug(f"连接清理错误: {e}")
        
        # 启动重连流程
        self._start_reconnection()
    
    def _start_reconnection(self):
        """启动重连流程"""
        try:
            # 通知主程序需要重连
            if self._reconnect_callback:
                self._reconnect_callback(True)  # True表示需要重连
            else:
                # 如果没有回调，直接尝试重连
                self._attempt_reconnection()
        except Exception as e:
            self.logger.error(f"启动重连流程失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            self._reconnecting = False
    
    def _attempt_reconnection(self):
        """尝试重连（内部使用）"""
        try:
            self.logger.info("尝试重新连接...")
            if self.connect():
                self.logger.info("重连成功")
                self._reconnecting = False
                return True
            else:
                self.logger.warning("重连失败")
                self._update_status(ConnectionStatus.ERROR)
                self._reconnecting = False
                return False
        except Exception as e:
            self.logger.error(f"重连尝试失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            self._reconnecting = False
            return False
    
    def reconnect_with_user_confirmation(self) -> bool:
        """
        带用户确认的重连（由主程序调用）
        
        Returns:
            bool: 重连是否成功
        """
        try:
            self._reconnecting = True
            self._update_status(ConnectionStatus.RECONNECTING)
            
            # 尝试重连
            if self.connect():
                self.logger.info("重连成功")
                self._reconnecting = False
                return True
            else:
                self.logger.warning("重连失败")
                self._update_status(ConnectionStatus.ERROR)
                self._reconnecting = False
                return False
                
        except Exception as e:
            self.logger.error(f"重连失败: {e}")
            self._update_status(ConnectionStatus.ERROR)
            self._reconnecting = False
            return False
    
    def disconnect(self):
        """断开连接"""
        try:
            self.logger.info("断开服务器连接...")
            self._connection_established = False
            
            # 停止监控
            self._stop_monitoring.set()
            if self._monitor_thread and self._monitor_thread.is_alive():
                self._monitor_thread.join(timeout=5)
            
            # 关闭线程池
            if hasattr(self, 'executor'):
                self.logger.debug("关闭消息处理线程池...")
                self.executor.shutdown(wait=False)
            
            # 关闭WebSocket连接
            if self.websocket:
                if self._loop:
                    try:
                        future = asyncio.run_coroutine_threadsafe(
                            self.websocket.close(), self._loop
                        )
                        future.result(timeout=5)
                    except Exception as e:
                        self.logger.debug(f"关闭WebSocket错误: {e}")
                self.websocket = None
            
            # 停止事件循环
            if self._loop:
                try:
                    self._loop.call_soon_threadsafe(self._loop.stop)
                    if self._loop_thread and self._loop_thread.is_alive():
                        self._loop_thread.join(timeout=5)
                except Exception as e:
                    self.logger.debug(f"停止事件循环错误: {e}")
                finally:
                    self._loop = None
                    self._loop_thread = None
            
            # 关闭SSH连接
            if self.sftp_client:
                try:
                    self.sftp_client.close()
                except Exception as e:
                    self.logger.debug(f"关闭SFTP错误: {e}")
                finally:
                    self.sftp_client = None
            
            if self.ssh_client:
                try:
                    self.ssh_client.close()
                except Exception as e:
                    self.logger.debug(f"关闭SSH错误: {e}")
                finally:
                    self.ssh_client = None
            
            # 清空队列
            while not self._outgoing_queue.empty():
                try:
                    self._outgoing_queue.get_nowait()
                except Empty:
                    break
            
            while not self._incoming_queue.empty():
                try:
                    self._incoming_queue.get_nowait()
                except Empty:
                    break
            
            self._update_status(ConnectionStatus.DISCONNECTED)
            self.logger.info("成功断开连接")
            
        except Exception as e:
            self.logger.error(f"断开连接时发生错误: {e}")
            self._update_status(ConnectionStatus.ERROR)
    
    def get_response_statistics(self) -> Dict[str, Any]:
        """
        获取响应处理统计信息
        
        Returns:
            Dict: 统计信息
        """
        return self._response_handler.get_statistics()
    
    def get_pending_sessions(self) -> List[str]:
        """
        获取待处理的音频会话列表
        
        Returns:
            List[str]: 会话ID列表
        """
        return self._response_handler.get_pending_sessions()
    
    def cancel_audio_session(self, session_id: str) -> bool:
        """
        取消指定的音频会话处理
        
        Args:
            session_id: 会话ID
            
        Returns:
            bool: 是否成功取消
        """
        return self._response_handler.cancel_session(session_id)
    
    def clear_pending_responses(self):
        """清理所有待处理的响应数据"""
        self._response_handler.clear_pending_data()
        self.logger.info("已清理所有待处理响应数据")
    
    def update_config(self, new_config: ConnectionConfig):
        """
        更新连接配置
        
        Args:
            new_config: 新的连接配置
        """
        # 检查关键连接参数是否改变
        config_changed = (
            self.config.hostname != new_config.hostname or
            self.config.port != new_config.port or
            self.config.connection_mode != new_config.connection_mode
        )
        
        old_config = self.config
        self.config = new_config
        
        if config_changed and self.is_connected():
            self.logger.info("关键连接配置已更改，断开连接...")
            self.disconnect()
            self.logger.info("请手动重新连接以使用新配置")
        else:
            self.logger.info("配置已更新")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()