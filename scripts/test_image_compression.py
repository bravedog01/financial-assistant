#!/usr/bin/env python3
"""
图片压缩功能测试脚本
用于验证图片压缩功能是否正常工作
"""
import os
import sys
import tempfile
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from utils.image_compressor import compress_image_pil, get_image_info


def test_compression():
    """测试压缩功能"""
    print("="*60)
    print("图片压缩功能测试".center(60))
    print("="*60 + "\n")
    
    # 检查PIL库
    try:
        from PIL import Image
        print("✅ PIL库已安装\n")
    except ImportError:
        print("❌ PIL库未安装")
        print("正在安装PIL库...")
        os.system("pip install Pillow")
        print("请重新运行此脚本\n")
        return
    
    # 创建测试图片（模拟大图片）
    print("创建测试图片...")
    test_image_path = os.path.join(tempfile.gettempdir(), "test_large_image.jpg")
    
    try:
        from PIL import Image
        import numpy as np
        
        # 创建一个4000x3000的测试图片（约12MB）
        img_array = np.random.randint(0, 255, (3000, 4000, 3), dtype=np.uint8)
        img = Image.fromarray(img_array, 'RGB')
        img.save(test_image_path, quality=95)
        
        print(f"✅ 测试图片已创建: {test_image_path}\n")
        
        # 显示原始信息
        info = get_image_info(test_image_path)
        print("📷 原始图片信息:")
        print(f"   - 大小: {info['size_mb']:.2f} MB")
        print(f"   - 尺寸: {info['width']} x {info['height']}")
        print(f"   - 格式: {info['format']}")
        print()
        
        # 测试压缩
        output_path = os.path.join(tempfile.gettempdir(), "test_compressed_image.jpg")
        
        print("🔄 开始压缩测试...")
        print(f"   - 目标大小: 9.5 MB")
        print(f"   - 最大尺寸: 2048 x 2048")
        print()
        
        success, message = compress_image_pil(
            test_image_path,
            output_path,
            max_size_mb=9.5,
            max_width=2048,
            max_height=2048
        )
        
        print()
        if success:
            print("✅ 压缩测试成功!")
            
            # 显示压缩后信息
            new_info = get_image_info(output_path)
            print("\n📊 压缩结果:")
            print(f"   - 原始大小: {info['size_mb']:.2f} MB")
            print(f"   - 压缩后大小: {new_info['size_mb']:.2f} MB")
            print(f"   - 压缩比: {(1 - new_info['size_mb']/info['size_mb'])*100:.1f}%")
            print(f"   - 原始尺寸: {info['width']} x {info['height']}")
            print(f"   - 新尺寸: {new_info['width']} x {new_info['height']}")
            
            print("\n✅ 图片压缩功能正常工作！")
        else:
            print(f"❌ 压缩测试失败: {message}")
        
        # 清理测试文件
        if os.path.exists(test_image_path):
            os.remove(test_image_path)
        if os.path.exists(output_path):
            os.remove(output_path)
        
        print("\n🧹 测试文件已清理")
        
    except ImportError:
        print("❌ numpy库未安装，跳过自动测试")
        print("\n您可以手动测试:")
        print("  python scripts/compress_image_interactive.py")
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


def test_compression_with_real_image():
    """测试真实图片"""
    print("\n" + "="*60)
    print("测试真实图片".center(60))
    print("="*60 + "\n")
    
    print("请输入图片路径进行测试:")
    print("(支持拖拽文件到终端)")
    
    image_path = input("\n图片路径: ").strip().strip('"').strip("'")
    
    if not image_path:
        print("❌ 未输入路径")
        return
    
    if not os.path.exists(image_path):
        print(f"❌ 文件不存在: {image_path}")
        return
    
    # 显示信息
    info = get_image_info(image_path)
    if 'error' in info:
        print(f"❌ 无法读取图片: {info['error']}")
        return
    
    print("\n📷 图片信息:")
    print(f"   - 大小: {info['size_mb']:.2f} MB")
    print(f"   - 尺寸: {info['width']} x {info['height']}")
    print(f"   - 格式: {info['format']}")
    
    if info['size_mb'] <= 10.0:
        print("\n✅ 图片大小正常（≤10MB），无需压缩")
        return
    
    # 压缩
    output_path = Path(image_path).parent / f"{Path(image_path).stem}_compressed.jpg"
    
    print(f"\n🔄 开始压缩...")
    
    success, message = compress_image_pil(
        image_path,
        str(output_path),
        max_size_mb=9.5
    )
    
    print()
    if success:
        print(f"✅ {message}")
        print(f"\n📁 压缩后文件: {output_path}")
    else:
        print(f"❌ {message}")


def main():
    """主函数"""
    print("\n" + "="*60)
    print("图片压缩功能验证工具".center(60))
    print("="*60 + "\n")
    
    print("请选择测试方式:")
    print("1. 自动测试（创建测试图片）")
    print("2. 测试真实图片")
    print("3. 退出")
    
    choice = input("\n请输入选项 (1-3): ").strip()
    
    if choice == "1":
        test_compression()
    elif choice == "2":
        test_compression_with_real_image()
    else:
        print("👋 再见！")


if __name__ == "__main__":
    main()
