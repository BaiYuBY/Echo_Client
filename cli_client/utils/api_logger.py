"""
API日志记录器

记录所有API请求和响应数据到文件中，用于调试和分析。
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from ..config.models import APILoggingConfig
from .logging import get_logger


class APILogger:
    """
    API日志记录器
    
    负责记录所有API请求和响应数据到指定目录中。
    """
    
    def __init__(self, config: APILoggingConfig):
        """
        初始化API日志记录器
        
        Args:
            config: API日志配置
        """
        self.config = config
        self.logger = get_logger(__name__)
        self.log_count = 0
        
        # 创建输出目录
        if self.config.enabled:
            self.output_dir = Path(self.config.output_directory)
            self.output_dir.mkdir(exist_ok=True)
            self.logger.info(f"API日志记录器已启用，输出目录: {self.output_dir.absolute()}")
            
            # 清理旧文件（如果超过最大文件数）
            self._cleanup_old_files()
        else:
            self.logger.info("API日志记录器已禁用")
    
    def log_request(self, request_data: Dict[str, Any], request_type: str = "unknown") -> None:
        """
        记录API请求
        
        Args:
            request_data: 请求数据
            request_type: 请求类型
        """
        if not self.config.enabled or not self.config.log_requests:
            return
        
        try:
            self._save_log_entry("request", request_type, request_data)
        except Exception as e:
            self.logger.error(f"记录API请求失败: {e}")
    
    def log_response(self, response_data: Dict[str, Any], response_type: str = "unknown") -> None:
        """
        记录API响应
        
        Args:
            response_data: 响应数据
            response_type: 响应类型
        """
        if not self.config.enabled or not self.config.log_responses:
            return
        
        try:
            # 处理音频数据
            processed_data = self._process_response_data(response_data)
            self._save_log_entry("response", response_type, processed_data)
        except Exception as e:
            self.logger.error(f"记录API响应失败: {e}")
    
    def log_websocket_message(self, message_data: Dict[str, Any], direction: str = "unknown") -> None:
        """
        记录WebSocket消息
        
        Args:
            message_data: 消息数据
            direction: 消息方向 (send/receive)
        """
        if not self.config.enabled or not self.config.log_websocket_messages:
            return
        
        try:
            # 处理音频数据
            processed_data = self._process_response_data(message_data)
            self._save_log_entry("websocket", direction, processed_data)
        except Exception as e:
            self.logger.error(f"记录WebSocket消息失败: {e}")
    
    def _process_response_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理响应数据，根据配置决定是否包含音频数据
        
        Args:
            data: 原始数据
            
        Returns:
            处理后的数据
        """
        if not self.config.include_audio_data:
            # 创建数据副本
            processed_data = {}
            
            for key, value in data.items():
                if key in ['audio_data', 'chunk_data'] and isinstance(value, str):
                    # 替换音频数据为长度信息
                    processed_data[key] = f"<AUDIO_DATA_LENGTH:{len(value)}>"
                elif isinstance(value, dict):
                    # 递归处理嵌套字典
                    processed_data[key] = self._process_response_data(value)
                elif isinstance(value, list):
                    # 处理列表
                    processed_data[key] = [
                        self._process_response_data(item) if isinstance(item, dict) else item
                        for item in value
                    ]
                else:
                    processed_data[key] = value
            
            return processed_data
        else:
            return data
    
    def _save_log_entry(self, log_type: str, sub_type: str, data: Dict[str, Any]) -> None:
        """
        保存日志条目
        
        Args:
            log_type: 日志类型 (request/response/websocket)
            sub_type: 子类型
            data: 数据
        """
        self.log_count += 1
        timestamp = datetime.now()
        
        # 创建文件名
        timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = f"{self.config.file_prefix}_{timestamp_str}_{log_type}_{sub_type}_{self.log_count:04d}.json"
        filepath = self.output_dir / filename
        
        # 准备日志数据
        log_entry = {
            "timestamp": timestamp.isoformat(),
            "log_count": self.log_count,
            "log_type": log_type,
            "sub_type": sub_type,
            "data": data
        }
        
        # 添加详细信息（如果启用）
        if self.config.detailed_logging:
            log_entry["metadata"] = {
                "data_size": len(str(data)),
                "has_audio": self._has_audio_data(data),
                "keys": list(data.keys()) if isinstance(data, dict) else None
            }
        
        # 保存到文件
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(log_entry, f, ensure_ascii=False, indent=2)
        
        # 输出日志
        self.logger.debug(f"API日志已保存: {filename}")
        
        # 显示简要信息
        if log_type == "response" and isinstance(data, dict):
            if 'type' in data:
                self.logger.info(f"📝 [{self.log_count:04d}] {log_type}({sub_type}): {data['type']}")
            elif 'text' in data:
                preview = str(data['text'])[:50]
                self.logger.info(f"📝 [{self.log_count:04d}] {log_type}({sub_type}): {preview}...")
    
    def _has_audio_data(self, data: Any) -> bool:
        """
        检查数据中是否包含音频数据
        
        Args:
            data: 要检查的数据
            
        Returns:
            是否包含音频数据
        """
        if isinstance(data, dict):
            for key, value in data.items():
                if key in ['audio_data', 'chunk_data'] and isinstance(value, str):
                    return True
                elif isinstance(value, (dict, list)):
                    if self._has_audio_data(value):
                        return True
        elif isinstance(data, list):
            for item in data:
                if self._has_audio_data(item):
                    return True
        
        return False
    
    def _cleanup_old_files(self) -> None:
        """清理旧的日志文件"""
        try:
            if not self.output_dir.exists():
                return
            
            # 获取所有日志文件
            log_files = list(self.output_dir.glob(f"{self.config.file_prefix}_*.json"))
            
            if len(log_files) > self.config.max_files:
                # 按修改时间排序
                log_files.sort(key=lambda f: f.stat().st_mtime)
                
                # 删除最旧的文件
                files_to_delete = log_files[:-self.config.max_files]
                for file_path in files_to_delete:
                    try:
                        file_path.unlink()
                        self.logger.debug(f"删除旧日志文件: {file_path.name}")
                    except Exception as e:
                        self.logger.warning(f"删除文件失败 {file_path.name}: {e}")
                
                self.logger.info(f"清理了 {len(files_to_delete)} 个旧日志文件")
        
        except Exception as e:
            self.logger.error(f"清理旧文件失败: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取日志统计信息
        
        Returns:
            统计信息
        """
        stats = {
            "enabled": self.config.enabled,
            "log_count": self.log_count,
            "output_directory": str(self.output_dir) if self.config.enabled else None,
            "config": {
                "log_requests": self.config.log_requests,
                "log_responses": self.config.log_responses,
                "log_websocket_messages": self.config.log_websocket_messages,
                "include_audio_data": self.config.include_audio_data,
                "max_files": self.config.max_files
            }
        }
        
        if self.config.enabled and self.output_dir.exists():
            log_files = list(self.output_dir.glob(f"{self.config.file_prefix}_*.json"))
            stats["current_files"] = len(log_files)
        
        return stats
    
    def update_config(self, new_config: APILoggingConfig) -> None:
        """
        更新配置
        
        Args:
            new_config: 新配置
        """
        old_enabled = self.config.enabled
        self.config = new_config
        
        if new_config.enabled and not old_enabled:
            # 重新启用
            self.output_dir = Path(self.config.output_directory)
            self.output_dir.mkdir(exist_ok=True)
            self.logger.info(f"API日志记录器已启用，输出目录: {self.output_dir.absolute()}")
        elif not new_config.enabled and old_enabled:
            # 禁用
            self.logger.info("API日志记录器已禁用")
    
    def cleanup(self) -> None:
        """清理资源"""
        if self.config.enabled:
            self.logger.info(f"API日志记录器关闭，共记录 {self.log_count} 条日志")