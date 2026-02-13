"""
系统恢复模块

提供系统级别的恢复和重启功能。
"""

import os
import sys
import time
import threading
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from .logging import get_logger
from .error_handler import ErrorType, RecoveryAction, ErrorInfo


@dataclass
class ComponentStatus:
    """组件状态"""
    name: str
    is_running: bool
    last_restart: Optional[float] = None
    restart_count: int = 0
    max_restarts: int = 3
    restart_window: float = 300.0  # 5分钟内的重启次数限制


class SystemRecovery:
    """系统恢复管理器"""
    
    def __init__(self):
        """初始化系统恢复管理器"""
        self.logger = get_logger(__name__)
        self._components: Dict[str, ComponentStatus] = {}
        self._restart_callbacks: Dict[str, Callable] = {}
        self._shutdown_callbacks: list = []
        self._recovery_lock = threading.Lock()
        
    def register_component(self, name: str, restart_callback: Callable, 
                          max_restarts: int = 3, restart_window: float = 300.0):
        """
        注册可恢复的组件
        
        Args:
            name: 组件名称
            restart_callback: 重启回调函数
            max_restarts: 最大重启次数
            restart_window: 重启时间窗口（秒）
        """
        with self._recovery_lock:
            self._components[name] = ComponentStatus(
                name=name,
                is_running=True,
                max_restarts=max_restarts,
                restart_window=restart_window
            )
            self._restart_callbacks[name] = restart_callback
            self.logger.debug(f"注册组件: {name}")
    
    def register_shutdown_callback(self, callback: Callable):
        """
        注册关闭回调函数
        
        Args:
            callback: 关闭回调函数
        """
        self._shutdown_callbacks.append(callback)
        self.logger.debug("注册关闭回调")
    
    def restart_component(self, component_name: str) -> bool:
        """
        重启指定组件
        
        Args:
            component_name: 组件名称
            
        Returns:
            是否成功重启
        """
        with self._recovery_lock:
            if component_name not in self._components:
                self.logger.error(f"未知组件: {component_name}")
                return False
            
            component = self._components[component_name]
            current_time = time.time()
            
            # 检查重启频率限制
            if component.last_restart:
                time_since_last = current_time - component.last_restart
                if time_since_last < component.restart_window:
                    if component.restart_count >= component.max_restarts:
                        self.logger.error(
                            f"组件 {component_name} 重启次数过多 "
                            f"({component.restart_count}/{component.max_restarts})"
                        )
                        return False
                else:
                    # 重置重启计数器
                    component.restart_count = 0
            
            try:
                self.logger.info(f"正在重启组件: {component_name}")
                
                # 标记组件为停止状态
                component.is_running = False
                
                # 调用重启回调
                restart_callback = self._restart_callbacks[component_name]
                success = restart_callback()
                
                if success:
                    component.is_running = True
                    component.last_restart = current_time
                    component.restart_count += 1
                    self.logger.info(f"组件 {component_name} 重启成功")
                    return True
                else:
                    self.logger.error(f"组件 {component_name} 重启失败")
                    return False
                    
            except Exception as e:
                self.logger.error(f"重启组件 {component_name} 时发生异常: {e}")
                return False
    
    def get_component_status(self, component_name: str) -> Optional[ComponentStatus]:
        """
        获取组件状态
        
        Args:
            component_name: 组件名称
            
        Returns:
            组件状态或None
        """
        return self._components.get(component_name)
    
    def get_all_components_status(self) -> Dict[str, ComponentStatus]:
        """
        获取所有组件状态
        
        Returns:
            所有组件状态字典
        """
        return self._components.copy()
    
    def is_component_healthy(self, component_name: str) -> bool:
        """
        检查组件是否健康
        
        Args:
            component_name: 组件名称
            
        Returns:
            组件是否健康
        """
        component = self._components.get(component_name)
        if not component:
            return False
        
        # 检查是否运行
        if not component.is_running:
            return False
        
        # 检查重启频率
        if component.restart_count >= component.max_restarts:
            if component.last_restart:
                time_since_last = time.time() - component.last_restart
                if time_since_last < component.restart_window:
                    return False
        
        return True
    
    def perform_system_recovery(self, error_info: ErrorInfo) -> bool:
        """
        执行系统级恢复
        
        Args:
            error_info: 错误信息
            
        Returns:
            是否成功恢复
        """
        component_name = error_info.context.get('component')
        
        if not component_name:
            self.logger.warning("无法确定需要恢复的组件")
            return False
        
        if error_info.recovery_action == RecoveryAction.RESTART_COMPONENT:
            return self.restart_component(component_name)
        elif error_info.recovery_action == RecoveryAction.SHUTDOWN:
            return self.graceful_shutdown()
        else:
            self.logger.warning(f"不支持的恢复动作: {error_info.recovery_action}")
            return False
    
    def graceful_shutdown(self) -> bool:
        """
        优雅关闭系统
        
        Returns:
            是否成功关闭
        """
        self.logger.info("开始优雅关闭系统")
        
        try:
            # 调用所有关闭回调
            for callback in self._shutdown_callbacks:
                try:
                    callback()
                except Exception as e:
                    self.logger.error(f"关闭回调执行失败: {e}")
            
            # 停止所有组件
            with self._recovery_lock:
                for component in self._components.values():
                    component.is_running = False
            
            self.logger.info("系统关闭完成")
            return True
            
        except Exception as e:
            self.logger.error(f"系统关闭过程中发生错误: {e}")
            return False
    
    def force_shutdown(self):
        """强制关闭系统"""
        self.logger.critical("强制关闭系统")
        try:
            self.graceful_shutdown()
        except:
            pass
        finally:
            os._exit(1)
    
    def create_recovery_plan(self, error_info: ErrorInfo) -> Dict[str, Any]:
        """
        创建恢复计划
        
        Args:
            error_info: 错误信息
            
        Returns:
            恢复计划字典
        """
        plan = {
            "error_type": error_info.error_type.value,
            "severity": error_info.severity.value,
            "recommended_action": error_info.recovery_action.value if error_info.recovery_action else "none",
            "steps": [],
            "estimated_time": 0,
            "success_probability": 0.0
        }
        
        if error_info.error_type == ErrorType.DEVICE_ERROR:
            plan["steps"] = [
                "检查设备连接",
                "重新初始化设备",
                "如果失败，提示用户重新选择设备"
            ]
            plan["estimated_time"] = 30
            plan["success_probability"] = 0.8
            
        elif error_info.error_type == ErrorType.CONNECTION_ERROR:
            plan["steps"] = [
                "检查网络连接",
                "重试连接",
                "如果失败，检查服务器配置",
                "提示用户检查网络设置"
            ]
            plan["estimated_time"] = 60
            plan["success_probability"] = 0.7
            
        elif error_info.error_type == ErrorType.AUDIO_ERROR:
            plan["steps"] = [
                "重启音频组件",
                "重新初始化音频设备",
                "检查音频驱动"
            ]
            plan["estimated_time"] = 45
            plan["success_probability"] = 0.9
            
        elif error_info.error_type == ErrorType.CONFIG_ERROR:
            plan["steps"] = [
                "备份当前配置",
                "恢复默认配置",
                "重新加载配置"
            ]
            plan["estimated_time"] = 15
            plan["success_probability"] = 0.95
            
        else:
            plan["steps"] = ["执行通用恢复流程"]
            plan["estimated_time"] = 30
            plan["success_probability"] = 0.5
        
        return plan


# 全局系统恢复管理器实例
global_system_recovery = SystemRecovery()