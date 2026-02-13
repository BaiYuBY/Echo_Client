"""
语言过滤器

基于Whisper识别结果进行语言检测和过滤，只允许指定语言的文本发送到服务器。
"""

import re
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
from ..config.models import LanguageFilterConfig
from ..utils.logging import get_logger


@dataclass
class FilterResult:
    """过滤结果"""
    allowed: bool
    detected_languages: List[str]
    filtered_reason: str = ""
    confidence: float = 0.0


class LanguageFilter:
    """
    语言过滤器
    
    根据配置的允许语言列表，过滤识别出的文本内容。
    """
    
    def __init__(self, config: LanguageFilterConfig):
        """
        初始化语言过滤器
        
        Args:
            config: 语言过滤配置
        """
        self.config = config
        self.logger = get_logger(__name__)
        
        # 语言检测模式
        self.detection_method = config.detection_method
        
        # 允许的语言列表
        self.allowed_languages = set(config.allowed_languages)
        
        # 语言字符范围映射（只保留非拉丁文字符）
        self._language_ranges = {
            'zh': [
                (0x4e00, 0x9fff),   # CJK统一汉字
                (0x3400, 0x4dbf),   # CJK扩展A
                (0x20000, 0x2a6df), # CJK扩展B
                (0x2a700, 0x2b73f), # CJK扩展C
                (0x2b740, 0x2b81f), # CJK扩展D
                (0x2b820, 0x2ceaf), # CJK扩展E
                (0x2ceb0, 0x2ebef), # CJK扩展F
                (0x30000, 0x3134f), # CJK扩展G
                (0x3007, 0x3007),   # 汉字数字零
                (0xff01, 0xff5e),   # 全角字符
            ],
            'ja': [
                (0x3040, 0x309f),   # 平假名
                (0x30a0, 0x30ff),   # 片假名
                (0x4e00, 0x9fff),   # 汉字（日文中也使用）
            ],
            'ko': [
                (0xac00, 0xd7af),   # 韩文音节
                (0x1100, 0x11ff),   # 韩文字母
                (0x3130, 0x318f),   # 韩文兼容字母
                (0xa960, 0xa97f),   # 韩文扩展A
                (0xd7b0, 0xd7ff),   # 韩文扩展B
            ],
            'ar': [
                (0x0600, 0x06ff),   # 阿拉伯文
                (0x0750, 0x077f),   # 阿拉伯文补充
                (0x08a0, 0x08ff),   # 阿拉伯文扩展A
                (0xfb50, 0xfdff),   # 阿拉伯文表现形式A
                (0xfe70, 0xfeff),   # 阿拉伯文表现形式B
            ],
            'ru': [
                (0x0400, 0x04ff),   # 西里尔字母
                (0x0500, 0x052f),   # 西里尔字母补充
                (0x2de0, 0x2dff),   # 西里尔字母扩展A
                (0xa640, 0xa69f),   # 西里尔字母扩展B
            ],
            'th': [
                (0x0e00, 0x0e7f),   # 泰文
            ],
            'hi': [
                (0x0900, 0x097f),   # 天城文（印地语）
            ],
            'he': [
                (0x0590, 0x05ff),   # 希伯来文
            ]
        }
        
        # 统计信息
        self._stats = {
            "total_filtered": 0,
            "allowed_count": 0,
            "blocked_count": 0,
            "language_detections": {}
        }
        
        self.logger.info(f"语言过滤器初始化完成，允许语言: {list(self.allowed_languages)}")
    
    def filter_text(self, text: str, whisper_language: Optional[str] = None) -> FilterResult:
        """
        过滤文本内容
        
        Args:
            text: 要过滤的文本
            whisper_language: Whisper检测到的语言（如果可用）
            
        Returns:
            FilterResult: 过滤结果
        """
        if not self.config.enabled:
            return FilterResult(
                allowed=True,
                detected_languages=[],
                filtered_reason="语言过滤已禁用"
            )
        
        if not text or not text.strip():
            return FilterResult(
                allowed=False,
                detected_languages=[],
                filtered_reason="文本为空"
            )
        
        self._stats["total_filtered"] += 1
        
        try:
            # 检测文本中的语言
            detected_languages = self._detect_languages_in_text(text, whisper_language)
            
            # 更新统计
            for lang in detected_languages:
                self._stats["language_detections"][lang] = self._stats["language_detections"].get(lang, 0) + 1
            
            # 检查是否所有检测到的语言都在允许列表中
            if self.config.strict_mode:
                # 严格模式：所有语言都必须在允许列表中
                allowed = all(lang in self.allowed_languages for lang in detected_languages)
                if not allowed:
                    disallowed = [lang for lang in detected_languages if lang not in self.allowed_languages]
                    reason = f"检测到不允许的语言: {disallowed}"
                else:
                    reason = "所有检测到的语言都被允许"
            else:
                # 宽松模式：至少有一种允许的语言
                allowed = any(lang in self.allowed_languages for lang in detected_languages)
                if not allowed:
                    reason = f"未检测到允许的语言，检测到: {detected_languages}"
                else:
                    reason = "检测到允许的语言"
            
            # 更新统计
            if allowed:
                self._stats["allowed_count"] += 1
            else:
                self._stats["blocked_count"] += 1
                if self.config.log_filtered_content:
                    self.logger.info(f"过滤文本: {text[:50]}... 原因: {reason}")
            
            result = FilterResult(
                allowed=allowed,
                detected_languages=detected_languages,
                filtered_reason=reason,
                confidence=1.0 if detected_languages else 0.0
            )
            
            self.logger.debug(f"语言过滤结果: {result.allowed}, 检测语言: {detected_languages}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"语言过滤失败: {e}")
            # 出错时默认允许通过
            return FilterResult(
                allowed=True,
                detected_languages=[],
                filtered_reason=f"过滤器错误: {e}"
            )
    
    def _detect_languages_in_text(self, text: str, whisper_language: Optional[str] = None) -> List[str]:
        """
        检测文本中的语言
        
        Args:
            text: 要检测的文本
            whisper_language: Whisper检测到的语言
            
        Returns:
            List[str]: 检测到的语言列表
        """
        detected_languages = set()
        
        # 优先使用Whisper检测结果
        if whisper_language and whisper_language != "auto" and whisper_language.strip():
            detected_languages.add(whisper_language)
            self.logger.debug(f"使用Whisper检测结果: {whisper_language}")
        
        # 基于非拉丁文字符检测语言（作为辅助或验证）
        char_based_languages = self._detect_by_character_ranges(text)
        if char_based_languages:
            detected_languages.update(char_based_languages)
            self.logger.debug(f"字符检测结果: {char_based_languages}")
        
        # 如果Whisper没有检测到语言，尝试基于常见词汇检测
        if not whisper_language or whisper_language == "auto":
            word_based_languages = self._detect_by_common_words(text)
            if word_based_languages:
                detected_languages.update(word_based_languages)
                self.logger.debug(f"词汇检测结果: {word_based_languages}")
        
        # 如果仍然没有检测到任何语言，且文本包含拉丁字母，默认为英语
        if not detected_languages and re.search(r'[a-zA-Z]', text):
            detected_languages.add('en')
            self.logger.debug("默认检测为英语（包含拉丁字母）")
        
        return list(detected_languages)
    
    def _detect_by_character_ranges(self, text: str) -> List[str]:
        """基于字符范围检测语言（仅检测非拉丁文字符）"""
        detected = []
        
        for lang, ranges in self._language_ranges.items():
            char_count = 0
            total_chars = 0
            
            for char in text:
                if char.isspace() or char in '.,!?;:()[]{}"\'-':
                    continue
                    
                total_chars += 1
                char_code = ord(char)
                
                for start, end in ranges:
                    if start <= char_code <= end:
                        char_count += 1
                        break
            
            # 提高检测阈值：该语言的字符占比超过30%才认为检测到该语言
            # 这样可以避免少量特殊字符导致的误检
            if total_chars > 0 and char_count / total_chars > 0.3:
                detected.append(lang)
                self.logger.debug(f"字符检测: {lang} ({char_count}/{total_chars} = {char_count/total_chars:.2%})")
        
        return detected
    
    def _detect_by_common_words(self, text: str) -> List[str]:
        """基于常见词汇检测语言"""
        detected = []
        text_lower = text.lower()
        
        # 常见词汇模式
        common_patterns = {
            'en': [
                r'\bthe\b', r'\band\b', r'\bof\b', r'\bto\b', r'\ba\b', r'\bin\b',
                r'\bis\b', r'\bit\b', r'\byou\b', r'\bthat\b', r'\bhe\b', r'\bwas\b',
                r'\bfor\b', r'\bon\b', r'\bare\b', r'\bas\b', r'\bwith\b', r'\bhis\b',
                r'\bhow\b', r'\bwhat\b', r'\bwhere\b', r'\bwhen\b', r'\bwhy\b', r'\bwho\b',
                r'\bhi\b', r'\bhello\b', r'\byes\b', r'\bno\b', r'\bthank\b', r'\bplease\b'
            ],
            'zh': [
                r'的', r'了', r'在', r'是', r'我', r'有', r'和', r'就', r'不', r'人',
                r'都', r'一', r'个', r'上', r'也', r'很', r'到', r'说', r'要', r'去',
                r'你', r'他', r'她', r'我们', r'你们', r'他们', r'这', r'那', r'什么', r'怎么'
            ],
            'fr': [
                r'\ble\b', r'\bla\b', r'\bde\b', r'\bet\b', r'\bun\b', r'\bune\b',
                r'\bje\b', r'\btu\b', r'\bil\b', r'\belle\b', r'\bnous\b', r'\bvous\b',
                r'\boui\b', r'\bnon\b', r'\bmerci\b', r'\bbonjour\b', r'\bcomment\b'
            ],
            'de': [
                r'\bder\b', r'\bdie\b', r'\bdas\b', r'\bund\b', r'\bein\b', r'\beine\b',
                r'\bich\b', r'\bdu\b', r'\ber\b', r'\bsie\b', r'\bwir\b', r'\bihr\b',
                r'\bja\b', r'\bnein\b', r'\bdanke\b', r'\bhallo\b', r'\bwie\b'
            ],
            'es': [
                r'\bel\b', r'\bla\b', r'\bde\b', r'\by\b', r'\bun\b', r'\buna\b',
                r'\byo\b', r'\btú\b', r'\bél\b', r'\bella\b', r'\bnosotros\b', r'\bvosotros\b',
                r'\bsí\b', r'\bno\b', r'\bgracias\b', r'\bhola\b', r'\bcómo\b'
            ],
            'it': [
                r'\bil\b', r'\bla\b', r'\bdi\b', r'\be\b', r'\bun\b', r'\buna\b',
                r'\bio\b', r'\btu\b', r'\begli\b', r'\blei\b', r'\bnoi\b', r'\bvoi\b',
                r'\bsì\b', r'\bno\b', r'\bgrazie\b', r'\bciao\b', r'\bcome\b'
            ],
            'pt': [
                r'\bo\b', r'\ba\b', r'\bde\b', r'\be\b', r'\bum\b', r'\buma\b',
                r'\beu\b', r'\btu\b', r'\bele\b', r'\bela\b', r'\bnós\b', r'\bvós\b',
                r'\bsim\b', r'\bnão\b', r'\bobrigado\b', r'\bolá\b', r'\bcomo\b'
            ]
        }
        
        for lang, patterns in common_patterns.items():
            matches = 0
            total_patterns = len(patterns)
            
            for pattern in patterns:
                if re.search(pattern, text_lower):
                    matches += 1
            
            # 如果匹配到足够多的常见词汇，认为检测到该语言
            # 对于短文本，匹配1个就够了；对于长文本，需要匹配更多
            min_matches = max(1, min(3, total_patterns // 6))
            if matches >= min_matches:
                detected.append(lang)
                self.logger.debug(f"词汇检测: {lang} (匹配 {matches}/{total_patterns} 个模式)")
        
        return detected
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取过滤统计信息
        
        Returns:
            Dict: 统计信息
        """
        return {
            **self._stats,
            "allowed_languages": list(self.allowed_languages),
            "detection_method": self.detection_method,
            "strict_mode": self.config.strict_mode
        }
    
    def reset_statistics(self):
        """重置统计信息"""
        self._stats = {
            "total_filtered": 0,
            "allowed_count": 0,
            "blocked_count": 0,
            "language_detections": {}
        }
        self.logger.info("语言过滤统计信息已重置")
    
    def update_config(self, new_config: LanguageFilterConfig):
        """
        更新配置
        
        Args:
            new_config: 新的配置
        """
        self.config = new_config
        self.allowed_languages = set(new_config.allowed_languages)
        self.detection_method = new_config.detection_method
        
        self.logger.info(f"语言过滤器配置已更新，允许语言: {list(self.allowed_languages)}")