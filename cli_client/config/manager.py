"""
配置管理器

负责配置文件的加载、保存和验证。
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, Union
from .models import (
    AudioConfig, VADConfig, WhisperConfig, ASRConfig, ConnectionConfig, 
    DisplayConfig, CLIConfig, DebugConfig, LanguageFilterConfig, APILoggingConfig, TTSConfig, CONFIG_CLASSES, 
    create_default_config, config_from_dict, config_to_dict
)
from ..utils.logging import get_logger, log_config_info


class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_dir: str = "configs"):
        """
        初始化配置管理器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
        self.logger = get_logger(__name__)
        self._configs = {}
        
        # 确保配置目录存在
        self.config_dir.mkdir(exist_ok=True)
        self.logger.info(f"配置目录: {self.config_dir.absolute()}")
    
    def _get_config_file_path(self, config_type: str) -> Path:
        """获取配置文件路径"""
        return self.config_dir / f"{config_type}_config.json"
    
    def load_config(self, config_type: str) -> Dict[str, Any]:
        """
        加载指定类型的配置
        
        Args:
            config_type: 配置类型 (audio, vad, whisper, connection, display, cli)
            
        Returns:
            配置数据字典
        """
        if config_type not in CONFIG_CLASSES:
            raise ValueError(f"未知的配置类型: {config_type}")
        
        config_file = self._get_config_file_path(config_type)
        
        try:
            if config_file.exists():
                with open(config_file, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                self.logger.info(f"成功加载配置文件: {config_file}")
                log_config_info(config_data, config_type)
            else:
                # 创建默认配置
                self.logger.warning(f"配置文件不存在，创建默认配置: {config_file}")
                default_config = create_default_config(config_type)
                config_data = config_to_dict(default_config)
                self.save_config(config_type, config_data)
            
            # 缓存配置
            self._configs[config_type] = config_data
            return config_data
            
        except json.JSONDecodeError as e:
            self.logger.error(f"配置文件格式错误 {config_file}: {e}")
            # 使用默认配置
            default_config = create_default_config(config_type)
            config_data = config_to_dict(default_config)
            self._configs[config_type] = config_data
            return config_data
        except Exception as e:
            self.logger.error(f"加载配置文件失败 {config_file}: {e}")
            raise
    
    def save_config(self, config_type: str, config_data: Dict[str, Any]) -> bool:
        """
        保存配置到文件
        
        Args:
            config_type: 配置类型
            config_data: 配置数据字典
            
        Returns:
            是否保存成功
        """
        if config_type not in CONFIG_CLASSES:
            raise ValueError(f"未知的配置类型: {config_type}")
        
        config_file = self._get_config_file_path(config_type)
        
        try:
            # 验证配置
            config_instance = config_from_dict(config_type, config_data)
            if hasattr(config_instance, 'validate') and not config_instance.validate():
                self.logger.error(f"配置验证失败: {config_type}")
                return False
            
            # 保存到文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=2, ensure_ascii=False)
            
            # 更新缓存
            self._configs[config_type] = config_data
            self.logger.info(f"配置保存成功: {config_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"保存配置文件失败 {config_file}: {e}")
            return False
    
    def get_audio_config(self) -> AudioConfig:
        """获取音频配置"""
        config_data = self.load_config("audio")
        return config_from_dict("audio", config_data)
    
    def get_vad_config(self) -> VADConfig:
        """获取VAD配置"""
        config_data = self.load_config("vad")
        return config_from_dict("vad", config_data)
    
    def get_whisper_config(self) -> WhisperConfig:
        """获取Whisper配置（已废弃，建议使用get_asr_config）"""
        config_data = self.load_config("whisper")
        return config_from_dict("whisper", config_data)
    
    def get_asr_config(self) -> ASRConfig:
        """获取ASR配置"""
        # 优先尝试加载新的asr_config.json
        asr_config_file = self._get_config_file_path("asr")
        if asr_config_file.exists():
            config_data = self.load_config("asr")
            return config_from_dict("asr", config_data)
        else:
            # 如果不存在，尝试从whisper_config.json迁移
            whisper_config_file = self._get_config_file_path("whisper")
            if whisper_config_file.exists():
                self.logger.info("检测到旧的whisper_config.json，正在迁移到asr_config.json")
                whisper_data = self.load_config("whisper")
                # 转换为ASR配置格式
                asr_data = {
                    "engine_type": "whisper",
                    "language": whisper_data.get("language", "auto"),
                    "device": whisper_data.get("device", "cuda"),
                    "enabled": whisper_data.get("enabled", True),
                    "enable_smart_merge": whisper_data.get("enable_smart_merge", True),
                    "merge_wait_timeout": whisper_data.get("merge_wait_timeout", 2.0),
                    "pause_resume_timeout": whisper_data.get("pause_resume_timeout", 0.3),
                    "model_size": whisper_data.get("model_size", "base"),
                    "fp16": whisper_data.get("fp16", False),
                    "model_path": "",
                    "hotwords": None
                }
                self.save_config("asr", asr_data)
                return config_from_dict("asr", asr_data)
            else:
                # 都不存在，创建默认配置
                config_data = self.load_config("asr")
                return config_from_dict("asr", config_data)
    
    def get_connection_config(self) -> ConnectionConfig:
        """获取连接配置"""
        config_data = self.load_config("connection")
        return config_from_dict("connection", config_data)
    
    def get_display_config(self) -> DisplayConfig:
        """获取显示配置"""
        config_data = self.load_config("display")
        return config_from_dict("display", config_data)
    
    def get_cli_config(self) -> CLIConfig:
        """获取CLI配置"""
        config_data = self.load_config("cli")
        return config_from_dict("cli", config_data)
    
    def get_debug_config(self) -> DebugConfig:
        """获取调试配置"""
        config_data = self.load_config("debug")
        return config_from_dict("debug", config_data)
    
    def get_tts_config(self) -> TTSConfig:
        """获取TTS配置"""
        config_data = self.load_config("tts")
        return config_from_dict("tts", config_data)
    
    def get_language_filter_config(self) -> LanguageFilterConfig:
        """获取语言过滤配置"""
        config_data = self.load_config("language_filter")
        return config_from_dict("language_filter", config_data)
    
    def get_api_logging_config(self) -> APILoggingConfig:
        """获取API日志记录配置"""
        config_data = self.load_config("api_logging")
        return config_from_dict("api_logging", config_data)
    
    def update_config(self, config_type: str, updates: Dict[str, Any]) -> bool:
        """
        更新配置
        
        Args:
            config_type: 配置类型
            updates: 要更新的配置项
            
        Returns:
            是否更新成功
        """
        try:
            # 加载当前配置
            current_config = self.load_config(config_type)
            
            # 应用更新
            current_config.update(updates)
            
            # 保存更新后的配置
            return self.save_config(config_type, current_config)
            
        except Exception as e:
            self.logger.error(f"更新配置失败 {config_type}: {e}")
            return False
    
    def validate_all_configs(self) -> Dict[str, bool]:
        """
        验证所有配置
        
        Returns:
            各配置类型的验证结果
        """
        results = {}
        
        for config_type in CONFIG_CLASSES.keys():
            try:
                config_data = self.load_config(config_type)
                config_instance = config_from_dict(config_type, config_data)
                
                if hasattr(config_instance, 'validate'):
                    results[config_type] = config_instance.validate()
                else:
                    results[config_type] = True
                    
            except Exception as e:
                self.logger.error(f"验证配置失败 {config_type}: {e}")
                results[config_type] = False
        
        return results
    
    def reset_config(self, config_type: str) -> bool:
        """
        重置配置为默认值
        
        Args:
            config_type: 配置类型
            
        Returns:
            是否重置成功
        """
        try:
            default_config = create_default_config(config_type)
            config_data = config_to_dict(default_config)
            return self.save_config(config_type, config_data)
            
        except Exception as e:
            self.logger.error(f"重置配置失败 {config_type}: {e}")
            return False
    
    def get_all_configs(self) -> Dict[str, Any]:
        """
        获取所有配置
        
        Returns:
            所有配置的字典
        """
        all_configs = {}
        
        for config_type in CONFIG_CLASSES.keys():
            try:
                all_configs[config_type] = self.load_config(config_type)
            except Exception as e:
                self.logger.error(f"获取配置失败 {config_type}: {e}")
                all_configs[config_type] = None
        
        return all_configs