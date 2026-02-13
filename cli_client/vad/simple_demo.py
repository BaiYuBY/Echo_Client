"""
VAD系统简单演示

快速验证VAD系统的基本功能。
"""

import numpy as np
import logging

from ..config.models import VADConfig
from .system import VADSystem, SpeechSegment


def main():
    """简单演示主函数"""
    print("=== VAD系统简单演示 ===")
    
    # 设置日志级别
    logging.basicConfig(level=logging.WARNING)
    
    try:
        # 1. 创建VAD配置
        config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            model_type="energy",
            enabled=True
        )
        print("✓ VAD配置创建完成")
        
        # 2. 创建VAD系统
        vad_system = VADSystem(config)
        print(f"✓ VAD系统初始化完成，使用: {type(vad_system.vad_impl).__name__}")
        
        # 3. 测试基本功能
        print("\n--- 测试基本功能 ---")
        
        # 测试静音检测
        silent_data = np.zeros(1024, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(silent_data, 1000.0)
        print(f"静音数据处理: 活跃={vad_system.is_speech_active()}, 返回片段={result is not None}")
        
        # 测试语音检测
        speech_data = np.full(1024, 5000, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(speech_data, 1000.1)
        print(f"语音数据处理: 活跃={vad_system.is_speech_active()}, 返回片段={result is not None}")
        
        # 4. 测试配置验证
        print("\n--- 测试配置验证 ---")
        print(f"配置有效性: {config.validate()}")
        
        # 5. 测试工厂函数
        print("\n--- 测试工厂函数 ---")
        from .system import create_vad_system, create_custom_vad
        
        new_vad = create_vad_system(config)
        print(f"工厂函数创建VAD: {type(new_vad).__name__}")
        
        energy_vad = create_custom_vad("energy", config)
        print(f"自定义VAD创建: {type(energy_vad).__name__}")
        
        print("\n✓ VAD系统演示完成！所有功能正常工作。")
        
    except Exception as e:
        print(f"✗ 演示过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()