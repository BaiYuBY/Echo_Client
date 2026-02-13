"""
VAD系统演示脚本

演示VAD系统的基本功能，不涉及实际音频录制。
"""

import numpy as np
import time
import logging

from ..config.models import VADConfig
from .system import VADSystem, SpeechSegment


def demo_vad_basic_functionality():
    """演示VAD基本功能"""
    print("=== VAD系统基本功能演示 ===")
    
    # 创建VAD配置
    config = VADConfig(
        threshold=0.5,
        min_speech_duration=0.3,
        min_silence_duration=0.5,
        model_type="energy",  # 使用能量检测
        enabled=True
    )
    
    # 创建VAD系统
    vad_system = VADSystem(config)
    print(f"✓ VAD系统初始化完成，使用: {type(vad_system.vad_impl).__name__}")
    
    # 设置回调函数
    def on_speech_start():
        print("🎤 检测到语音开始")
    
    def on_speech_end(segment: SpeechSegment):
        duration = segment.end_time - segment.start_time
        print(f"🔇 语音结束 - 时长: {duration:.2f}秒, 音频长度: {len(segment.audio_data)}")
    
    vad_system.set_speech_callbacks(on_speech_start, on_speech_end)
    print("✓ 回调函数设置完成")
    
    return vad_system


def demo_speech_detection_simulation():
    """模拟语音检测过程"""
    print("\n=== 语音检测模拟演示 ===")
    
    vad_system = demo_vad_basic_functionality()
    
    # 模拟音频数据序列
    base_time = time.time()
    
    print("模拟音频处理序列:")
    
    # 1. 静音阶段
    print("1. 处理静音数据...")
    for i in range(3):
        silent_data = np.zeros(1024, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(silent_data, base_time + i * 0.1)
        status = "活跃" if vad_system.is_speech_active() else "静音"
        print(f"   时间 {i*0.1:.1f}s: 状态={status}, 返回片段={result is not None}")
    
    # 2. 语音阶段
    print("2. 处理语音数据...")
    for i in range(5):
        # 创建高能量音频数据
        speech_data = np.random.randint(-3000, 3000, 1024, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(speech_data, base_time + 0.3 + i * 0.1)
        status = "活跃" if vad_system.is_speech_active() else "静音"
        duration = vad_system.get_current_speech_duration()
        print(f"   时间 {0.3 + i*0.1:.1f}s: 状态={status}, 持续时长={duration:.1f}s, 返回片段={result is not None}")
    
    # 3. 静音结束阶段
    print("3. 处理结束静音...")
    for i in range(6):
        silent_data = np.zeros(1024, dtype=np.int16).tobytes()
        result = vad_system.process_audio_chunk(silent_data, base_time + 0.8 + i * 0.1)
        status = "活跃" if vad_system.is_speech_active() else "静音"
        print(f"   时间 {0.8 + i*0.1:.1f}s: 状态={status}, 返回片段={result is not None}")
        
        if result is not None:
            print(f"   ✓ 检测到完整语音片段！")
            break


def demo_vad_configuration():
    """演示VAD配置功能"""
    print("\n=== VAD配置演示 ===")
    
    # 测试不同的配置
    configs = [
        ("高灵敏度", VADConfig(threshold=0.3, model_type="energy")),
        ("中等灵敏度", VADConfig(threshold=0.5, model_type="energy")),
        ("低灵敏度", VADConfig(threshold=0.8, model_type="energy")),
    ]
    
    for name, config in configs:
        print(f"\n{name}配置:")
        print(f"  阈值: {config.threshold}")
        print(f"  最小语音时长: {config.min_speech_duration}s")
        print(f"  最小静音时长: {config.min_silence_duration}s")
        
        # 验证配置
        is_valid = config.validate()
        print(f"  配置有效性: {'✓' if is_valid else '✗'}")


def demo_vad_interface():
    """演示VAD接口功能"""
    print("\n=== VAD接口演示 ===")
    
    from .system import EnergyVAD, create_custom_vad
    
    config = VADConfig(model_type="energy")
    
    # 创建不同的VAD实现
    energy_vad = create_custom_vad("energy", config)
    print(f"✓ 创建能量VAD: {type(energy_vad).__name__}")
    
    # 测试语音检测
    test_audio = np.random.randint(-2000, 2000, 1024, dtype=np.int16)
    result = energy_vad.detect_speech(test_audio)
    print(f"  测试音频检测结果: {result}")
    
    # 测试阈值设置
    energy_vad.set_threshold(0.7)
    print("✓ 阈值设置完成")


def main():
    """主演示函数"""
    # 设置简单的日志
    logging.basicConfig(level=logging.WARNING)  # 只显示警告和错误
    
    try:
        print("CLI语音客户端 - VAD系统演示")
        print("=" * 50)
        
        demo_vad_basic_functionality()
        demo_speech_detection_simulation()
        demo_vad_configuration()
        demo_vad_interface()
        
        print("\n" + "=" * 50)
        print("✓ VAD系统演示完成！")
        print("VAD系统已成功集成到CLI语音客户端中。")
        
    except Exception as e:
        print(f"演示过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()