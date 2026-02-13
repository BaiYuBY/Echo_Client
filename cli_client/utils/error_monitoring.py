"""
错误监控模块

提供错误监控、分析和报告功能。
"""

import time
import json
import threading
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from collections import defaultdict, deque
from .logging import get_logger
from .error_handler import ErrorInfo, ErrorType, ErrorSeverity


@dataclass
class ErrorPattern:
    """错误模式"""
    pattern_id: str
    error_types: List[ErrorType]
    frequency_threshold: int
    time_window: float
    description: str
    suggested_action: str


@dataclass
class ErrorAlert:
    """错误警报"""
    alert_id: str
    pattern: ErrorPattern
    triggered_at: float
    error_count: int
    recent_errors: List[ErrorInfo]
    severity: ErrorSeverity


class ErrorMonitor:
    """错误监控器"""
    
    def __init__(self, max_history: int = 1000):
        """
        初始化错误监控器
        
        Args:
            max_history: 最大历史记录数量
        """
        self.logger = get_logger(__name__)
        self._max_history = max_history
        self._error_history: deque = deque(maxlen=max_history)
        self._error_counts: Dict[ErrorType, int] = defaultdict(int)
        self._error_patterns: List[ErrorPattern] = []
        self._active_alerts: Dict[str, ErrorAlert] = {}
        self._alert_callbacks: List[Callable] = []
        self._monitoring_lock = threading.Lock()
        
        # 初始化默认错误模式
        self._initialize_default_patterns()
    
    def _initialize_default_patterns(self):
        """初始化默认错误模式"""
        patterns = [
            ErrorPattern(
                pattern_id="frequent_device_errors",
                error_types=[ErrorType.DEVICE_ERROR],
                frequency_threshold=3,
                time_window=300.0,  # 5分钟
                description="设备错误频繁发生",
                suggested_action="检查设备连接和驱动程序"
            ),
            ErrorPattern(
                pattern_id="connection_instability",
                error_types=[ErrorType.CONNECTION_ERROR, ErrorType.NETWORK_ERROR],
                frequency_threshold=5,
                time_window=600.0,  # 10分钟
                description="网络连接不稳定",
                suggested_action="检查网络连接和服务器状态"
            ),
            ErrorPattern(
                pattern_id="audio_processing_issues",
                error_types=[ErrorType.AUDIO_ERROR, ErrorType.PROCESSING_ERROR],
                frequency_threshold=4,
                time_window=300.0,  # 5分钟
                description="音频处理问题频发",
                suggested_action="重启音频组件或检查音频设备"
            ),
            ErrorPattern(
                pattern_id="system_instability",
                error_types=[ErrorType.SYSTEM_ERROR],
                frequency_threshold=1,
                time_window=60.0,  # 1分钟
                description="系统错误",
                suggested_action="立即检查系统状态，可能需要重启"
            )
        ]
        
        self._error_patterns.extend(patterns)
        self.logger.debug(f"初始化了 {len(patterns)} 个默认错误模式")
    
    def add_error_pattern(self, pattern: ErrorPattern):
        """
        添加错误模式
        
        Args:
            pattern: 错误模式
        """
        with self._monitoring_lock:
            self._error_patterns.append(pattern)
            self.logger.debug(f"添加错误模式: {pattern.pattern_id}")
    
    def register_alert_callback(self, callback: Callable[[ErrorAlert], None]):
        """
        注册警报回调函数
        
        Args:
            callback: 警报回调函数
        """
        self._alert_callbacks.append(callback)
        self.logger.debug("注册警报回调")
    
    def record_error(self, error_info: ErrorInfo):
        """
        记录错误信息
        
        Args:
            error_info: 错误信息
        """
        with self._monitoring_lock:
            # 添加到历史记录
            self._error_history.append(error_info)
            
            # 更新计数
            self._error_counts[error_info.error_type] += 1
            
            # 检查错误模式
            self._check_error_patterns(error_info)
            
            self.logger.debug(f"记录错误: {error_info.error_type.value}")
    
    def _check_error_patterns(self, new_error: ErrorInfo):
        """
        检查错误模式
        
        Args:
            new_error: 新的错误信息
        """
        current_time = time.time()
        
        for pattern in self._error_patterns:
            if new_error.error_type not in pattern.error_types:
                continue
            
            # 统计时间窗口内的相关错误
            window_start = current_time - pattern.time_window
            related_errors = [
                error for error in self._error_history
                if (error.timestamp >= window_start and 
                    error.error_type in pattern.error_types)
            ]
            
            # 检查是否达到阈值
            if len(related_errors) >= pattern.frequency_threshold:
                self._trigger_alert(pattern, related_errors, current_time)
    
    def _trigger_alert(self, pattern: ErrorPattern, related_errors: List[ErrorInfo], 
                      triggered_at: float):
        """
        触发警报
        
        Args:
            pattern: 错误模式
            related_errors: 相关错误列表
            triggered_at: 触发时间
        """
        alert_id = f"{pattern.pattern_id}_{int(triggered_at)}"
        
        # 检查是否已经有活跃的相同模式警报
        existing_alert = None
        for alert in self._active_alerts.values():
            if alert.pattern.pattern_id == pattern.pattern_id:
                existing_alert = alert
                break
        
        if existing_alert:
            # 更新现有警报
            existing_alert.error_count = len(related_errors)
            existing_alert.recent_errors = related_errors[-10:]  # 保留最近10个错误
            self.logger.debug(f"更新警报: {existing_alert.alert_id}")
        else:
            # 创建新警报
            alert = ErrorAlert(
                alert_id=alert_id,
                pattern=pattern,
                triggered_at=triggered_at,
                error_count=len(related_errors),
                recent_errors=related_errors[-10:],  # 保留最近10个错误
                severity=self._determine_alert_severity(pattern, related_errors)
            )
            
            self._active_alerts[alert_id] = alert
            self.logger.warning(f"触发警报: {alert_id} - {pattern.description}")
            
            # 调用警报回调
            for callback in self._alert_callbacks:
                try:
                    callback(alert)
                except Exception as e:
                    self.logger.error(f"警报回调执行失败: {e}")
    
    def _determine_alert_severity(self, pattern: ErrorPattern, 
                                related_errors: List[ErrorInfo]) -> ErrorSeverity:
        """
        确定警报严重程度
        
        Args:
            pattern: 错误模式
            related_errors: 相关错误列表
            
        Returns:
            警报严重程度
        """
        # 基于错误类型和频率确定严重程度
        if ErrorType.SYSTEM_ERROR in pattern.error_types:
            return ErrorSeverity.CRITICAL
        
        error_count = len(related_errors)
        if error_count >= pattern.frequency_threshold * 2:
            return ErrorSeverity.HIGH
        elif error_count >= pattern.frequency_threshold * 1.5:
            return ErrorSeverity.MEDIUM
        else:
            return ErrorSeverity.LOW
    
    def get_active_alerts(self) -> List[ErrorAlert]:
        """
        获取活跃警报
        
        Returns:
            活跃警报列表
        """
        return list(self._active_alerts.values())
    
    def dismiss_alert(self, alert_id: str) -> bool:
        """
        解除警报
        
        Args:
            alert_id: 警报ID
            
        Returns:
            是否成功解除
        """
        with self._monitoring_lock:
            if alert_id in self._active_alerts:
                del self._active_alerts[alert_id]
                self.logger.info(f"解除警报: {alert_id}")
                return True
            return False
    
    def get_error_statistics(self, time_window: Optional[float] = None) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Args:
            time_window: 时间窗口（秒），None表示全部历史
            
        Returns:
            错误统计字典
        """
        with self._monitoring_lock:
            if time_window:
                cutoff_time = time.time() - time_window
                errors = [e for e in self._error_history if e.timestamp >= cutoff_time]
            else:
                errors = list(self._error_history)
            
            if not errors:
                return {"total_errors": 0, "time_window": time_window}
            
            stats = {
                "total_errors": len(errors),
                "time_window": time_window,
                "by_type": defaultdict(int),
                "by_severity": defaultdict(int),
                "error_rate": 0.0,
                "most_common_type": None,
                "first_error_time": min(e.timestamp for e in errors),
                "last_error_time": max(e.timestamp for e in errors)
            }
            
            for error in errors:
                stats["by_type"][error.error_type.value] += 1
                stats["by_severity"][error.severity.value] += 1
            
            # 计算错误率（每分钟错误数）
            if time_window and time_window > 0:
                stats["error_rate"] = len(errors) / (time_window / 60.0)
            
            # 找出最常见的错误类型
            if stats["by_type"]:
                stats["most_common_type"] = max(stats["by_type"], key=stats["by_type"].get)
            
            return dict(stats)
    
    def get_error_trends(self, time_window: float = 3600.0, 
                        bucket_size: float = 300.0) -> Dict[str, List[int]]:
        """
        获取错误趋势数据
        
        Args:
            time_window: 时间窗口（秒）
            bucket_size: 时间桶大小（秒）
            
        Returns:
            错误趋势字典
        """
        with self._monitoring_lock:
            current_time = time.time()
            start_time = current_time - time_window
            
            # 创建时间桶
            num_buckets = int(time_window / bucket_size)
            trends = {error_type.value: [0] * num_buckets for error_type in ErrorType}
            
            for error in self._error_history:
                if error.timestamp >= start_time:
                    # 计算错误属于哪个时间桶
                    bucket_index = int((error.timestamp - start_time) / bucket_size)
                    if 0 <= bucket_index < num_buckets:
                        trends[error.error_type.value][bucket_index] += 1
            
            return trends
    
    def export_error_report(self, filepath: str, time_window: Optional[float] = None):
        """
        导出错误报告
        
        Args:
            filepath: 文件路径
            time_window: 时间窗口（秒）
        """
        try:
            report = {
                "generated_at": time.time(),
                "time_window": time_window,
                "statistics": self.get_error_statistics(time_window),
                "active_alerts": [asdict(alert) for alert in self.get_active_alerts()],
                "error_patterns": [asdict(pattern) for pattern in self._error_patterns]
            }
            
            # 添加详细错误历史（最近100个）
            if time_window:
                cutoff_time = time.time() - time_window
                recent_errors = [e for e in self._error_history if e.timestamp >= cutoff_time]
            else:
                recent_errors = list(self._error_history)
            
            report["recent_errors"] = [
                {
                    "error_type": error.error_type.value,
                    "message": error.message,
                    "severity": error.severity.value,
                    "timestamp": error.timestamp,
                    "context": error.context
                }
                for error in recent_errors[-100:]  # 最近100个错误
            ]
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"错误报告已导出到: {filepath}")
            
        except Exception as e:
            self.logger.error(f"导出错误报告失败: {e}")
    
    def clear_history(self):
        """清空错误历史"""
        with self._monitoring_lock:
            self._error_history.clear()
            self._error_counts.clear()
            self._active_alerts.clear()
            self.logger.info("已清空错误历史")


# 全局错误监控器实例
global_error_monitor = ErrorMonitor()