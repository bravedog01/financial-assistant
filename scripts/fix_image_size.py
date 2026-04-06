#!/usr/bin/env python3
"""
图片大小超限 - 一键修复工具
自动检测并压缩超过10MB的图片
"""
import os
import sys
import tempfile
import requests
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from utils.image_compressor import compress_image_pil, get_image_info


def download_and_compress(url: str, output_dir: str = None) -> str:
    """
    下载网络图片并压缩
    
    Args:
        url: 图片URL
        output_dir: 输出目录
    
    Returns:
        压缩后的本地路径或错误信息
    """
    try:
        print(f"📥 正在下载图片...")
        print(f"   URL: {url[:60]}...")
        
        # 下载图片
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # 保存到临时文件
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, "downloaded_image.jpg")
        
        with open(temp_file, 'wb') as f:
            f.write(response.content)
        
        size_mb = os.path.getsize(temp_file) / (1024 * 1024)
        print(f"✅ 下载完成，大小: {size_mb:.2f} MB")
        
        if size_mb <= 10.0:
            print(f"✅ 图片大小正常，无需压缩")
            return temp_file
        
        # 需要压缩
        print(f"\n⚠️  图片过大 ({size_mb:.2f}MB > 10MB)，开始压缩...")
        
        # 确定输出路径
        if output_dir:
            output_file = os.path.join(output_dir, "compressed_image.jpg")
        else:
            output_file = os.path.join(temp_dir, "compressed_image.jpg")
        
        success, message = compress_image_pil(
            temp_file,
            output_file,
            max_size_mb=9.5,
            max_width=2048,
            max_height=2048
        )
        
        if success:
            print(f"\n✅ {message}")
            print(f"📁 压缩后路径: {output_file}")
            
            # 清理原文件
            os.remove(temp_file)
            
            return output_file
        else:
            print(f"\n❌ {message}")
            return None
            
    except Exception as e:
        print(f"❌ 下载失败: {e}")
        return None


def fix_image(input_path: str) -> str:
    """
    修复图片大小问题
    
    Args:
        input_path: 图片路径或URL
    
    Returns:
        可用的图片路径或错误信息
    """
    print("\n" + "="*60)
    print("图片大小超限 - 一键修复".center(60))
    print("="*60 + "\n")
    
    # 检查PIL库
    try:
        from PIL import Image
    except ImportError:
        print("❌ PIL库未安装")
        print("正在安装...")
        os.system("pip install Pillow")
        print("请重新运行此脚本")
        return None
    
    # 判断是URL还是本地路径
    if input_path.startswith('http://') or input_path.startswith('https://'):
        print("🌐 检测到网络图片URL\n")
        return download_and_compress(input_path)
    else:
        print(f"📁 检测到本地图片路径\n")
        
        if not os.path.exists(input_path):
            print(f"❌ 文件不存在: {input_path}")
            return None
        
        # 检查大小
        info = get_image_info(input_path)
        if 'error' in info:
            print(f"❌ 无法读取图片: {info['error']}")
            return None
        
        print(f"📷 原始图片信息:")
        print(f"   - 大小: {info['size_mb']:.2f} MB")
        print(f"   - 尺寸: {info['width']} x {info['height']}")
        print(f"   - 格式: {info['format']}")
        
        if info['size_mb'] <= 10.0:
            print(f"\n✅ 图片大小正常（≤10MB），无需修复")
            return input_path
        
        # 需要压缩
        print(f"\n⚠️  图片过大 ({info['size_mb']:.2f}MB > 10MB)，开始压缩...")
        
        output_path = Path(input_path).parent / f"{Path(input_path).stem}_fixed.jpg"
        
        success, message = compress_image_pil(
            input_path,
            str(output_path),
            max_size_mb=9.5,
            max_width=2048,
            max_height=2048
        )
        
        if success:
            print(f"\n✅ {message}")
            print(f"📁 压缩后路径: {output_path}")
            return str(output_path)
        else:
            print(f"\n❌ {message}")
            return None


def interactive_fix():
    """交互式修复"""
    print("\n" + "="*60)
    print("图片大小超限 - 一键修复工具".center(60))
    print("="*60)
    print("\n遇到错误：")
    print("❌ API请求失败: The request failed because the size of the")
    print("   input image (13 MiB) exceeds the limit (10 MiB)")
    print("\n" + "="*60 + "\n")
    
    print("请输入图片路径或URL：")
    print("（支持拖拽文件到终端，或粘贴网络图片URL）\n")
    
    input_path = input("图片路径/URL: ").strip().strip('"').strip("'")
    
    if not input_path:
        print("\n❌ 未输入路径")
        return
    
    result = fix_image(input_path)
    
    if result:
        print("\n" + "="*60)
        print("✅ 修复成功！")
        print("="*60)
        print(f"\n可用的图片路径：")
        print(f"  {result}")
        print(f"\n您现在可以使用此路径进行发票识别：")
        print(f"  - 如果是本地路径：直接使用")
        print(f"  - 如果需要URL：上传到图床获取URL")
        print("\n" + "="*60)


def main():
    """主函数"""
    if len(sys.argv) > 1:
        # 命令行参数模式
        input_path = sys.argv[1]
        result = fix_image(input_path)
        
        if result:
            print(f"\n✅ 修复后的图片路径: {result}")
            # 返回路径供其他脚本使用
            return result
    else:
        # 交互式模式
        interactive_fix()


if __name__ == "__main__":
    main()
