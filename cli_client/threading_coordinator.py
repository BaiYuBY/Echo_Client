"""
多线程协调器

负责启动和管理各个独立线程，实现线程间通信和同步，实现优雅的关闭机制。
Requirements: 6.4, 7.2
"""

import threading
import time
import queue
import logging
from typing import Dict, List, Optional, Callable, Any
from enum import Enum
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, Future


class ThreadState(Enum):
    """线程状态枚举"""
    NOT_STARTED = "not_started"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class ThreadInfo:
    """线程信息"""
    name: str
    thread: Optional[threading.Thread]
    state: ThreadState
    start_time: Optional[float]
    stop_event: threading.Event
    error: Optional[Exception]
    restart_count: int = 0


class ThreadingCoordinator:
    """
    多线程协调器
    
    管理应用程序中的所有独立线程，提供线程间通信和同步机制。
    """
    
    def __init__(self):
        """初始化线程协调器"""
        self.logger = logging.getLogger(__name__)
        
        # 线程管理
        self.threads: Dict[str, ThreadInfo] = {}
        self.coordinator_lock = threading.RLock()
        
        # 全局停止事件
        self.global_stop_event = threading.Event()
        
        # 线程池执行器
        self.executor = ThreadPoolExecutor(
            max_workers=8, 
            thread_name_prefix="CLIVoiceClient"
        )
        
        # 线程间通信队列
        self.message_queues: Dict[str, queue.Queue] = {}
        
        # 监控线程
        self.monitor_thread: Optional[threading.Thread] = None
        self.monitor_running = False
        
        # 回调函数
        self.thread_callbacks: Dict[str, List[Callable]] = {}
        
        self.logger.info("线程协调器初始化完成")
    
    def register_thread(self, name: str, target: Callable, 
                       args: tuple = (), kwargs: dict = None,
                       daemon: bool = True, auto_restart: bool = False) -> bool:
        """
        注册一个线程
        
        Args:
            name: 线程名称
            target: 线程目标函数
            args: 函数参数
            kwargs: 函数关键字参数
            daemon: 是否为守护线程
            auto_restart: 是否自动重启
            
        Returns:
            是否注册成功
        """
        with self.coordinator_lock:
            if name in self.threads:
                self.logger.warning(f"线程 '{name}' 已存在")
                return False
            
            try:
                kwargs = kwargs or {}
                stop_event = threading.Event()
                
                # 创建线程
                thread = threading.Thread(
                    target=self._thread_wrapper,
                    args=(name, target, stop_event, args, kwargs),
                    name=name,
                    daemon=daemon
                )
                
                # 创建线程信息
                thread_info = ThreadInfo(
                    name=name,
                    thread=thread,
                    state=ThreadState.NOT_STARTED,
                    start_time=None,
                    stop_event=stop_event,
                    error=None
                )
                
                self.threads[name] = thread_info
                
                # 创建消息队列
                self.message_queues[name] = queue.Queue(maxsize=100)
                
                # 初始化回调列表
                self.thread_callbacks[name] = []
                
                self.logger.info(f"线程 '{name}' 注册成功")
                return True
                
            except Exception as e:
                self.logger.error(f"注册线程 '{name}' 失败: {e}")
                return False
    
    def start_thread(self, name: str) -> bool:
        """
        启动指定线程
        
        Args:
            name: 线程名称
            
        Returns:
            是否启动成功
        """
        with self.coordinator_lock:
            if name not in self.threads:
                self.logger.error(f"线程 '{name}' 未注册")
                return False
            
            thread_info = self.threads[name]
            
            if thread_info.state == ThreadState.RUNNING:
                self.logger.warning(f"线程 '{name}' 已在运行")
                return True
            
            try:
                thread_info.state = ThreadState.STARTING
                thread_info.start_time = time.time()
                thread_info.error = None
                
                thread_info.thread.start()
                
                # 等待线程启动确认
                time.sleep(0.1)
                
                if thread_info.thread.is_alive():
                    thread_info.state = ThreadState.RUNNING
                    self.logger.info(f"线程 '{name}' 启动成功")
                    self._trigger_callbacks(name, "started")
                    return True
                else:
                    thread_info.state = ThreadState.ERROR
                    self.logger.error(f"线程 '{name}' 启动失败")
                    return False
                
            except Exception as e:
                thread_info.state = ThreadState.ERROR
                thread_info.error = e
                self.logger.error(f"启动线程 '{name}' 失败: {e}")
                return False
    
    def stop_thread(self, name: str, timeout: float = 5.0) -> bool:
        """
        停止指定线程
        
        Args:
            name: 线程名称
            timeout: 超时时间
            
        Returns:
            是否停止成功
        """
        with self.coordinator_lock:
            if name not in self.threads:
                self.logger.error(f"线程 '{name}' 未注册")
                return False
            
            thread_info = self.threads[name]
            
            if thread_info.state != ThreadState.RUNNING:
                self.logger.warning(f"线程 '{name}' 未在运行")
                return True
            
            try:
                thread_info.state = ThreadState.STOPPING
                
                # 设置停止事件
                thread_info.stop_event.set()
                
                # 等待线程结束
                if thread_info.thread.is_alive():
                    thread_info.thread.join(timeout=timeout)
                
                if thread_info.thread.is_alive():
                    self.logger.warning(f"线程 '{name}' 在超时后仍在运行")
                    thread_info.state = ThreadState.ERROR
                    return False
                else:
                    thread_info.state = ThreadState.STOPPED
                    self.logger.info(f"线程 '{name}' 已停止")
                    self._trigger_callbacks(name, "stopped")
                    return True
                
            except Exception as e:
                thread_info.state = ThreadState.ERROR
                thread_info.error = e
                self.logger.error(f"停止线程 '{name}' 失败: {e}")
                return False
    
    def start_all_threads(self) -> bool:
        """
        启动所有已注册的线程
        
        Returns:
            是否全部启动成功
        """
        self.logger.info("启动所有线程...")
        
        success_count = 0
        total_count = len(self.threads)
        
        with self.coordinator_lock:
            thread_names = list(self.threads.keys())
        
        for name in thread_names:
            if self.start_thread(name):
                success_count += 1
            else:
                self.logger.error(f"启动线程 '{name}' 失败")
        
        # 启动监控线程
        self._start_monitor()
        
        self.logger.info(f"线程启动完成: {success_count}/{total_count}")
        return success_count == total_count
    
    def stop_all_threads(self, timeout: float = 10.0) -> bool:
        """
        停止所有线程
        
        Args:
            timeout: 总超时时间
            
        Returns:
            是否全部停止成功
        """
        self.logger.info("停止所有线程...")
        
        # 设置全局停止事件
        self.global_stop_event.set()
        
        # 停止监控线程
        self._stop_monitor()
        
        success_count = 0
        total_count = len(self.threads)
        
        # 计算每个线程的超时时间
        per_thread_timeout = timeout / max(1, total_count)
        
        with self.coordinator_lock:
            thread_names = list(self.threads.keys())
        
        for name in thread_names:
            if self.stop_thread(name, per_thread_timeout):
                success_count += 1
            else:
                self.logger.error(f"停止线程 '{name}' 失败")
        
        # 关闭线程池
        try:
            self.executor.shutdown(wait=True)
        except Exception as e:
            self.logger.error(f"关闭线程池失败: {e}")
        
        self.logger.info(f"线程停止完成: {success_count}/{total_count}")
        return success_count == total_count
    
    def _thread_wrapper(self, name: str, target: Callable, stop_event: threading.Event,
                       args: tuple, kwargs: dict):
        """
        线程包装器，提供统一的线程管理
        
        Args:
            name: 线程名称
            target: 目标函数
            stop_event: 停止事件
            args: 函数参数
            kwargs: 函数关键字参数
        """
        try:
            self.logger.debug(f"线程 '{name}' 开始执行")
            
            # 将停止事件添加到kwargs中，供目标函数使用
            kwargs['stop_event'] = stop_event
            kwargs['global_stop_event'] = self.global_stop_event
            kwargs['message_queue'] = self.message_queues.get(name)
            
            # 执行目标函数
            target(*args, **kwargs)
            
            self.logger.debug(f"线程 '{name}' 正常结束")
            
        except Exception as e:
            with self.coordinator_lock:
                if name in self.threads:
                    self.threads[name].error = e
                    self.threads[name].state = ThreadState.ERROR
            
            self.logger.error(f"线程 '{name}' 执行错误: {e}")
            self._trigger_callbacks(name, "error", e)
        
        finally:
            with self.coordinator_lock:
                if name in self.threads and self.threads[name].state == ThreadState.RUNNING:
                    self.threads[name].state = ThreadState.STOPPED
    
    def send_message(self, target_thread: str, message: Any, timeout: float = 1.0) -> bool:
        """
        向指定线程发送消息
        
        Args:
            target_thread: 目标线程名称
            message: 消息内容
            timeout: 超时时间
            
        Returns:
            是否发送成功
        """
        try:
            if target_thread not in self.message_queues:
                self.logger.error(f"目标线程 '{target_thread}' 不存在")
                return False
            
            message_queue = self.message_queues[target_thread]
            message_queue.put(message, timeout=timeout)
            
            self.logger.debug(f"消息已发送到线程 '{target_thread}'")
            return True
            
        except queue.Full:
            self.logger.warning(f"线程 '{target_thread}' 消息队列已满")
            return False
        except Exception as e:
            self.logger.error(f"发送消息到线程 '{target_thread}' 失败: {e}")
            return False
    
    def receive_message(self, thread_name: str, timeout: float = 0.1) -> Optional[Any]:
        """
        接收发送给指定线程的消息
        
        Args:
            thread_name: 线程名称
            timeout: 超时时间
            
        Returns:
            接收到的消息，如果没有消息则返回None
        """
        try:
            if thread_name not in self.message_queues:
                return None
            
            message_queue = self.message_queues[thread_name]
            return message_queue.get(timeout=timeout)
            
        except queue.Empty:
            return None
        except Exception as e:
            self.logger.error(f"接收线程 '{thread_name}' 消息失败: {e}")
            return None
    
    def register_callback(self, thread_name: str, callback: Callable) -> bool:
        """
        注册线程事件回调
        
        Args:
            thread_name: 线程名称
            callback: 回调函数 (event_type, thread_name, data)
            
        Returns:
            是否注册成功
        """
        try:
            if thread_name not in self.thread_callbacks:
                self.thread_callbacks[thread_name] = []
            
            self.thread_callbacks[thread_name].append(callback)
            return True
            
        except Exception as e:
            self.logger.error(f"注册回调失败: {e}")
            return False
    
    def _trigger_callbacks(self, thread_name: str, event_type: str, data: Any = None):
        """触发线程事件回调"""
        callbacks = self.thread_callbacks.get(thread_name, [])
        for callback in callbacks:
            try:
                callback(event_type, thread_name, data)
            except Exception as e:
                self.logger.error(f"回调执行失败: {e}")
    
    def _start_monitor(self):
        """启动监控线程"""
        if self.monitor_running:
            return
        
        self.monitor_running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_threads,
            name="ThreadMonitor",
            daemon=True
        )
        self.monitor_thread.start()
        self.logger.info("线程监控已启动")
    
    def _stop_monitor(self):
        """停止监控线程"""
        if not self.monitor_running:
            return
        
        self.monitor_running = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2.0)
        
        self.logger.info("线程监控已停止")
    
    def _monitor_threads(self):
        """监控线程状态"""
        while self.monitor_running and not self.global_stop_event.is_set():
            try:
                with self.coordinator_lock:
                    for name, thread_info in self.threads.items():
                        if thread_info.state == ThreadState.RUNNING:
                            if not thread_info.thread.is_alive():
                                self.logger.warning(f"线程 '{name}' 意外停止")
                                thread_info.state = ThreadState.ERROR
                                self._trigger_callbacks(name, "unexpected_stop")
                
                time.sleep(1.0)  # 每秒检查一次
                
            except Exception as e:
                self.logger.error(f"线程监控错误: {e}")
                time.sleep(1.0)
    
    def get_thread_status(self, name: str) -> Optional[Dict[str, Any]]:
        """
        获取线程状态
        
        Args:
            name: 线程名称
            
        Returns:
            线程状态信息
        """
        with self.coordinator_lock:
            if name not in self.threads:
                return None
            
            thread_info = self.threads[name]
            
            return {
                'name': thread_info.name,
                'state': thread_info.state.value,
                'is_alive': thread_info.thread.is_alive() if thread_info.thread else False,
                'start_time': thread_info.start_time,
                'restart_count': thread_info.restart_count,
                'error': str(thread_info.error) if thread_info.error else None,
                'queue_size': self.message_queues[name].qsize() if name in self.message_queues else 0
            }
    
    def get_all_thread_status(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有线程状态
        
        Returns:
            所有线程的状态信息
        """
        with self.coordinator_lock:
            status = {}
            for name in self.threads:
                status[name] = self.get_thread_status(name)
            return status
    
    def is_healthy(self) -> bool:
        """
        检查所有线程是否健康
        
        Returns:
            是否所有线程都健康
        """
        with self.coordinator_lock:
            for thread_info in self.threads.values():
                if thread_info.state in [ThreadState.ERROR, ThreadState.STOPPING]:
                    return False
                if thread_info.state == ThreadState.RUNNING and not thread_info.thread.is_alive():
                    return False
            return True
    
    def cleanup(self):
        """清理资源"""
        try:
            self.logger.info("清理线程协调器资源...")
            
            # 停止所有线程
            self.stop_all_threads()
            
            # 清空消息队列
            for queue_obj in self.message_queues.values():
                while not queue_obj.empty():
                    try:
                        queue_obj.get_nowait()
                    except:
                        break
            
            # 清理数据结构
            self.threads.clear()
            self.message_queues.clear()
            self.thread_callbacks.clear()
            
            self.logger.info("线程协调器资源清理完成")
            
        except Exception as e:
            self.logger.error(f"清理线程协调器资源失败: {e}")