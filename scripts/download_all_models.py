#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CLI语音客户端 - 模型下载脚本
下载所有需要的AI模型到本地
"""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Optional

# 颜色输出（Windows和Linux/Mac兼容）
try:
    import colorama
    colorama.init()
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'
except ImportError:
    GREEN = YELLOW = RED = BLUE = RESET = BOLD = ''


def print_info(msg: str):
    print(f"{GREEN}[信息]{RESET} {msg}")


def print_warning(msg: str):
    print(f"{YELLOW}[警告]{RESET} {msg}")


def print_error(msg: str):
    print(f"{RED}[错误]{RESET} {msg}")


def print_success(msg: str):
    print(f"{GREEN}[成功]{RESET} {msg}")


def print_header(msg: str):
    print(f"\n{BOLD}{BLUE}{'='*50}{RESET}")
    print(f"{BOLD}{BLUE}{msg}{RESET}")
    print(f"{BOLD}{BLUE}{'='*50}{RESET}\n")


def check_package(package_name: str, import_name: Optional[str] = None) -> bool:
    """检查Python包是否安装"""
    if import_name is None:
        import_name = package_name
    try:
        __import__(import_name)
        return True
    except ImportError:
        return False


def get_model_size(path: str) -> str:
    """获取文件或目录大小（人类可读格式）"""
    try:
        if os.path.isfile(path):
            size = os.path.getsize(path)
        elif os.path.isdir(path):
            size = sum(
                os.path.getsize(os.path.join(dirpath, filename))
                for dirpath, dirnames, filenames in os.walk(path)
                for filename in filenames
            )
        else:
            return "未知"

        # 转换为人类可读格式
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} TB"
    except Exception:
        return "未知"


def download_whisper_model(model_size: str) -> bool:
    """下载Whisper模型"""
    try:
        print_info(f"正在下载Whisper {model_size}模型...")
        import whisper

        # 获取缓存目录
        cache_dir = os.path.join(os.path.expanduser('~'), '.cache', 'whisper')
        model_file = os.path.join(cache_dir, f"{model_size}.pt")

        # 检查是否已存在
        if os.path.exists(model_file):
            size = get_model_size(model_file)
            print_warning(f"Whisper {model_size}模型已存在 ({size})，跳过下载")
            return True

        # 下载模型
        model = whisper.load_model(model_size)

        # 验证下载
        if os.path.exists(model_file):
            size = get_model_size(model_file)
            print_success(f"Whisper {model_size}模型下载完成 ({size})")
            return True
        else:
            print_error(f"Whisper {model_size}模型下载失败：文件不存在")
            return False

    except ImportError:
        print_error("openai-whisper未安装，请先安装: pip install openai-whisper")
        return False
    except Exception as e:
        print_error(f"下载Whisper {model_size}模型失败: {e}")
        return False


def download_silero_vad_model() -> bool:
    """下载Silero VAD模型"""
    try:
        print_info("正在下载Silero VAD模型...")
        import torch

        # 获取缓存目录
        cache_dir = torch.hub.get_dir()
        model_dir = os.path.join(cache_dir, 'snakers4_silero-vad_master')

        # 检查是否已存在
        if os.path.exists(model_dir):
            size = get_model_size(model_dir)
            print_warning(f"Silero VAD模型已存在 ({size})，跳过下载")
            return True

        # 下载模型
        model, utils = torch.hub.load(
            repo_or_dir='snakers4/silero-vad',
            model='silero_vad',
            force_reload=False,
            onnx=False
        )

        # 验证下载
        if os.path.exists(model_dir):
            size = get_model_size(model_dir)
            print_success(f"Silero VAD模型下载完成 ({size})")
            return True
        else:
            print_warning("Silero VAD模型可能已下载，但无法验证路径")
            return True

    except ImportError:
        print_error("torch未安装，请先安装: pip install torch")
        return False
    except Exception as e:
        print_error(f"下载Silero VAD模型失败: {e}")
        return False


def download_funasr_model(model_name: str = "FunAudioLLM/Fun-ASR-Nano-2512", hub: str = "ms") -> bool:
    """下载FunASR模型"""
    try:
        print_info(f"正在下载FunASR模型: {model_name} (从{hub})...")

        # 首先检查funasr是否安装
        try:
            from funasr import AutoModel
        except ImportError as e:
            print_warning("funasr未安装，跳过FunASR模型下载")
            print_info("如需使用FunASR，请先安装: pip install funasr")
            print_info(f"详细错误: {e}")
            return False

        import os

        # 确定模型目录（尝试多个可能的路径）
        possible_dirs = []
        if hub == "hf":
            # HuggingFace可能的路径格式
            possible_dirs.append(os.path.expanduser(
                f'~/.cache/huggingface/hub/models--{model_name.replace("/", "--")}'))
            possible_dirs.append(os.path.expanduser(
                f'~/.cache/huggingface/hub/{model_name.replace("/", "--")}'))
        else:
            # ModelScope路径
            possible_dirs.append(os.path.expanduser(
                f'~/.cache/modelscope/hub/models/{model_name}'))
            possible_dirs.append(os.path.expanduser(
                f'~/.cache/modelscope/hub/{model_name}'))

        # 检查是否已存在
        existing_dir = None
        for model_dir in possible_dirs:
            if os.path.exists(model_dir):
                existing_dir = model_dir
                size = get_model_size(model_dir)
                print_warning(f"FunASR模型已存在 ({size})，跳过下载")
                print_info(f"模型位置: {model_dir}")
                return True

        # 如果不存在，尝试下载
        print_info(f"模型将下载到: {possible_dirs[0]}")

        # 优先使用ModelScope（国内更快，更稳定）
        if hub == "ms":
            print_info("使用ModelScope下载（推荐，国内更快更稳定）")
        elif hub == "hf":
            print_info("提示: 如果下载失败，可以尝试使用ModelScope (hub='ms')")

        try:
            # 尝试下载模型
            model = AutoModel(
                model=model_name,
                hub=hub,
                trust_remote_code=False,
                disable_update=True
            )
            print_success("FunASR模型加载成功")
        except Exception as e:
            error_msg = str(e)
            print_error(f"加载FunASR模型失败: {e}")

            # 如果是HuggingFace失败，尝试ModelScope
            if hub == "hf" and ("not registered" in error_msg or "not found" in error_msg.lower()):
                print_info("尝试使用ModelScope下载...")
                try:
                    model = AutoModel(
                        model=model_name,
                        hub="ms",  # 切换到ModelScope
                        trust_remote_code=True,
                        disable_update=True
                    )
                    print_success("FunASR模型从ModelScope加载成功")
                except Exception as e2:
                    print_error(f"ModelScope下载也失败: {e2}")
                    print_info("提示: 模型可能正在下载中，请稍后重试")
                    print_info("或者检查网络连接和模型名称是否正确")
                    import traceback
                    traceback.print_exc()
                    return False
            else:
                print_info("提示: 模型可能正在下载中，请稍后重试")
                print_info("或者检查网络连接和模型名称是否正确")
                import traceback
                traceback.print_exc()
                return False

        # 验证下载（检查所有可能的路径）
        downloaded_dir = None
        for model_dir in possible_dirs:
            if os.path.exists(model_dir):
                downloaded_dir = model_dir
                break

        # 也检查model对象是否有model_path属性
        if downloaded_dir is None and hasattr(model, 'model_path'):
            if os.path.exists(model.model_path):
                downloaded_dir = model.model_path

        if downloaded_dir:
            size = get_model_size(downloaded_dir)
            print_success(f"FunASR模型下载完成 ({size})")
            print_info(f"模型位置: {downloaded_dir}")
            return True
        else:
            print_warning("FunASR模型可能已下载，但无法验证路径")
            print_info("提示: 模型可能已下载，将在首次使用时自动加载")
            return True

    except ImportError as e:
        print_warning("funasr未安装，跳过FunASR模型下载")
        print_info("如需使用FunASR，请先安装: pip install funasr")
        print_info(f"详细错误: {e}")
        return False
    except Exception as e:
        print_error(f"下载FunASR模型失败: {e}")
        import traceback
        print_info("详细错误信息:")
        traceback.print_exc()
        return False


def show_model_locations():
    """显示所有模型的存储位置"""
    print_header("模型存储位置")

    # Whisper模型位置
    whisper_dir = os.path.join(os.path.expanduser('~'), '.cache', 'whisper')
    print(f"\n{BOLD}Whisper模型位置:{RESET}")
    print(f"  {whisper_dir}")
    if os.path.exists(whisper_dir):
        models = [f for f in os.listdir(whisper_dir) if f.endswith('.pt')]
        if models:
            print(
                f"  已下载的模型: {', '.join([m.replace('.pt', '') for m in models])}")
            for model in models:
                model_path = os.path.join(whisper_dir, model)
                size = get_model_size(model_path)
                print(f"    - {model.replace('.pt', '')}: {size}")
        else:
            print("  (暂无模型)")
    else:
        print("  (目录不存在)")

    # Silero VAD模型位置
    try:
        import torch
        vad_dir = torch.hub.get_dir()
        print(f"\n{BOLD}Silero VAD模型位置:{RESET}")
        print(f"  {vad_dir}")
        vad_model_dir = os.path.join(vad_dir, 'snakers4_silero-vad_master')
        if os.path.exists(vad_model_dir):
            size = get_model_size(vad_model_dir)
            print(f"  模型大小: {size}")
        else:
            print("  (模型未下载)")
    except ImportError:
        print(f"\n{BOLD}Silero VAD模型位置:{RESET}")
        print("  (torch未安装)")

    # FunASR模型位置
    funasr_dir = os.path.expanduser('~/.cache/modelscope/hub/models')
    funasr_dir_hf = os.path.expanduser('~/.cache/huggingface/hub')
    print(f"\n{BOLD}FunASR模型位置:{RESET}")
    print(f"  ModelScope: {funasr_dir}")
    print(f"  HuggingFace: {funasr_dir_hf}")
    if os.path.exists(funasr_dir):
        models = []
        for root, dirs, files in os.walk(funasr_dir):
            if 'FunAudioLLM' in root:
                models.append(root)
        if models:
            for model_path in models[:3]:  # 只显示前3个
                size = get_model_size(model_path)
                print(f"    - {model_path}: {size}")
        else:
            print("  (暂无模型)")
    elif os.path.exists(funasr_dir_hf):
        print("  (HuggingFace缓存目录存在)")
    else:
        print("  (目录不存在)")


def main():
    """主函数"""
    print_header("CLI语音客户端 - 模型下载脚本")

    # 检查Python环境
    print_info(f"Python版本: {sys.version}")
    print_info(f"Python路径: {sys.executable}\n")

    # 检查必要的包
    print_header("检查依赖")
    required_packages = {
        'whisper': 'openai-whisper',
        'torch': 'torch'
    }

    missing_packages = []
    for import_name, package_name in required_packages.items():
        if check_package(import_name):
            print_success(f"{package_name} 已安装")
        else:
            print_error(f"{package_name} 未安装")
            missing_packages.append(package_name)

    if missing_packages:
        print_error(f"\n缺少必要的包: {', '.join(missing_packages)}")
        print_info("请先运行环境安装脚本或手动安装: pip install " +
                   " ".join(missing_packages))
        return 1

    # 询问要下载的模型
    print_header("选择要下载的模型")

    # Whisper模型选择
    whisper_models = ['tiny', 'base', 'small', 'medium', 'large']
    print(f"\n{BOLD}Whisper模型 (语音识别):{RESET}")
    print("  1. tiny (最快，精度较低)")
    print("  2. base (推荐，平衡速度和精度)")
    print("  3. small (较慢，精度较高)")
    print("  4. medium (慢，精度高)")
    print("  5. large (最慢，精度最高)")
    print("  6. 全部下载")
    print("  0. 跳过")

    whisper_choice = input(f"\n请选择Whisper模型 (默认: 2-base): ").strip()
    if not whisper_choice:
        whisper_choice = "2"

    selected_whisper = []
    if whisper_choice == "6":
        selected_whisper = whisper_models
    elif whisper_choice in ["1", "2", "3", "4", "5"]:
        selected_whisper = [whisper_models[int(whisper_choice) - 1]]
    elif whisper_choice == "0":
        print_info("跳过Whisper模型下载")
    else:
        print_warning("无效选择，使用默认: base")
        selected_whisper = ['base']

    # Silero VAD模型
    print(f"\n{BOLD}Silero VAD模型 (语音活动检测):{RESET}")
    vad_choice = input("是否下载? (Y/n, 默认: Y): ").strip().lower()
    download_vad = vad_choice != 'n'

    # FunASR模型
    print(f"\n{BOLD}FunASR模型 (可选，中文优化):{RESET}")
    print("  提示: 默认使用ModelScope (ms)，国内下载更快更稳定")
    funasr_choice = input("是否下载? (y/N, 默认: N): ").strip().lower()
    download_funasr = funasr_choice == 'y'

    hub_choice = "ms"  # 默认使用ModelScope
    if download_funasr:
        hub_input = input("选择下载源 (ms/hf, 默认: ms): ").strip().lower()
        if hub_input in ["ms", "hf"]:
            hub_choice = hub_input
        else:
            hub_choice = "ms"  # 默认使用ModelScope

    # 开始下载
    print_header("开始下载模型")

    results = {
        'whisper': {},
        'vad': False,
        'funasr': False
    }

    # 下载Whisper模型
    if selected_whisper:
        print(f"\n{BOLD}下载Whisper模型 ({len(selected_whisper)}个)...{RESET}")
        for model_size in selected_whisper:
            results['whisper'][model_size] = download_whisper_model(model_size)

    # 下载Silero VAD模型
    if download_vad:
        print(f"\n{BOLD}下载Silero VAD模型...{RESET}")
        results['vad'] = download_silero_vad_model()

    # 下载FunASR模型
    if download_funasr:
        print(f"\n{BOLD}下载FunASR模型 (从{hub_choice})...{RESET}")
        results['funasr'] = download_funasr_model(hub=hub_choice)

    # 显示结果摘要
    print_header("下载结果摘要")

    if results['whisper']:
        print(f"\n{BOLD}Whisper模型:{RESET}")
        for model_size, success in results['whisper'].items():
            status = "✓" if success else "✗"
            print(f"  {status} {model_size}")

    print(f"\n{BOLD}Silero VAD模型:{RESET}")
    status = "✓" if results['vad'] else "✗"
    print(f"  {status} {'已下载' if results['vad'] else '未下载'}")

    print(f"\n{BOLD}FunASR模型:{RESET}")
    status = "✓" if results['funasr'] else "✗"
    print(f"  {status} {'已下载' if results['funasr'] else '未下载'}")

    # 显示模型位置
    show_model_locations()

    print_header("完成")
    print_success("模型下载脚本执行完成！")
    print_info("提示: 模型会在首次使用时自动下载，无需手动安装")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n用户中断下载")
        sys.exit(1)
    except Exception as e:
        print_error(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
