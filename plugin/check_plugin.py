#!/usr/bin/env python3
"""
插件完整性检查脚本
用于诊断插件加载问题
"""
import os
import sys

def check_plugin():
    print("=" * 50)
    print("插件完整性检查")
    print("=" * 50)
    
    # 检查当前目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    print(f"\n当前目录: {current_dir}")
    
    # 检查必需文件
    required_files = [
        'main.py',
        'metadata.yaml',
        '_conf_schema.json',
        'models.py',
        'parser.py',
        'filter.py',
        'router.py',
        'renderer.py',
        'sender.py',
        'webhook_server.py',
        'websocket_server.py'
    ]
    
    print("\n检查必需文件:")
    all_exist = True
    for file in required_files:
        file_path = os.path.join(current_dir, file)
        exists = os.path.exists(file_path)
        status = "✓" if exists else "✗"
        print(f"  {status} {file}")
        if not exists:
            all_exist = False
    
    if not all_exist:
        print("\n❌ 部分文件缺失！")
        return False
    
    # 检查 main.py 中的类
    print("\n检查 main.py 中的类定义:")
    try:
        with open(os.path.join(current_dir, 'main.py'), 'r', encoding='utf-8') as f:
            content = f.read()
            
        # 检查关键内容
        checks = {
            '@register': '@register 装饰器',
            'class OpsAlertForwarder': 'OpsAlertForwarder 类',
            'def __init__': '__init__ 方法',
            'async def terminate': 'terminate 方法'
        }
        
        for key, desc in checks.items():
            if key in content:
                print(f"  ✓ 找到 {desc}")
            else:
                print(f"  ✗ 缺少 {desc}")
                all_exist = False
        
    except Exception as e:
        print(f"  ✗ 读取 main.py 失败: {e}")
        return False
    
    if all_exist:
        print("\n✅ 插件文件完整！")
        return True
    else:
        print("\n❌ 插件文件不完整！")
        return False

if __name__ == '__main__':
    result = check_plugin()
    sys.exit(0 if result else 1)
