#!/usr/bin/env python3
"""
从tmp文件夹中筛选所有data.type为stream_completed的JSON文件
并将其复制到results文件夹中
"""

import json
import shutil
from pathlib import Path


def filter_stream_completed_files():
    """筛选并复制stream_completed类型的文件"""
    
    # 定义源文件夹和目标文件夹
    source_dir = Path("tmp")
    target_dir = Path("results")
    
    # 创建目标文件夹（如果不存在）
    target_dir.mkdir(exist_ok=True)
    
    # 统计信息
    total_files = 0
    matched_files = 0
    error_files = 0
    
    print(f"开始扫描 {source_dir} 文件夹...")
    print("-" * 60)
    
    # 遍历tmp文件夹中的所有JSON文件
    for json_file in source_dir.glob("*.json"):
        total_files += 1
        
        try:
            # 读取JSON文件
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 检查data.type是否为stream_completed
            if data.get('data', {}).get('type') == 'stream_completed':
                matched_files += 1
                
                # 复制文件到results文件夹
                target_file = target_dir / json_file.name
                shutil.copy2(json_file, target_file)
                
                print(f"✓ 已复制: {json_file.name}")
                
                # 显示一些关键信息
                session_id = data['data'].get('session_id', 'N/A')
                full_text = data['data'].get('full_text', '')
                text_preview = full_text[:50] + "..." if len(full_text) > 50 else full_text
                print(f"  Session ID: {session_id}")
                print(f"  文本预览: {text_preview}")
                print()
                
        except json.JSONDecodeError:
            error_files += 1
            print(f"✗ JSON解析错误: {json_file.name}")
        except Exception as e:
            error_files += 1
            print(f"✗ 处理错误: {json_file.name} - {e}")
    
    # 输出统计信息
    print("-" * 60)
    print(f"扫描完成！")
    print(f"总文件数: {total_files}")
    print(f"匹配文件数: {matched_files}")
    print(f"错误文件数: {error_files}")
    print(f"结果已保存到: {target_dir.absolute()}")


if __name__ == "__main__":
    filter_stream_completed_files()
