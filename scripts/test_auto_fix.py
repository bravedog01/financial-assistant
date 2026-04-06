#!/usr/bin/env python3
"""
测试自动下载和压缩功能
"""
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from tools.invoice_tools import check_and_compress_image


def test_local_image():
    """测试本地图片自动压缩"""
    print("="*60)
    print("测试1: 本地图片自动压缩")
    print("="*60)
    print()
    
    # 创建测试图片
    from PIL import Image
    import numpy as np
    import tempfile
    
    # 创建大图片
    temp_dir = tempfile.gettempdir()
    test_image = os.path.join(temp_dir, "test_large.jpg")
    
    print("创建测试图片（15MB）...")
    img_array = np.random.randint(0, 255, (3000, 4000, 3), dtype=np.uint8)
    img = Image.fromarray(img_array, 'RGB')
    img.save(test_image, quality=95)
    
    size_mb = os.path.getsize(test_image) / (1024 * 1024)
    print(f"✅ 测试图片已创建，大小: {size_mb:.2f} MB\n")
    
    # 测试自动压缩
    print("测试自动压缩功能...")
    result = check_and_compress_image(test_image)
    
    print()
    if os.path.exists(result):
        new_size = os.path.getsize(result) / (1024 * 1024)
        print(f"✅ 测试成功！")
        print(f"   - 原始大小: {size_mb:.2f} MB")
        print(f"   - 压缩后大小: {new_size:.2f} MB")
        print(f"   - 压缩比: {(1 - new_size/size_mb)*100:.1f}%")
        
        # 清理
        os.remove(test_image)
        os.remove(result)
        print("\n🧹 测试文件已清理")
    else:
        print(f"❌ 测试失败: {result}")


def test_url_image():
    """测试网络图片自动下载和压缩"""
    print("\n" + "="*60)
    print("测试2: 网络图片自动下载和压缩")
    print("="*60)
    print()
    
    # 使用一个示例URL（实际测试时请替换为真实URL）
    test_url = "https://via.placeholder.com/150"
    
    print(f"测试URL: {test_url}")
    print("注意：这是一个小图片（<10MB），仅测试下载功能\n")
    
    result = check_and_compress_image(test_url)
    
    print()
    if os.path.exists(result):
        print(f"✅ 测试成功！")
        print(f"   - 图片已下载到: {result}")
        
        # 清理
        try:
            os.remove(result)
            print("🧹 测试文件已清理")
        except:
            pass
    elif result.startswith('http'):
        print(f"⚠️  返回了URL而不是本地路径，可能下载失败")
    else:
        print(f"返回结果: {result[:100]}...")


def main():
    """主函数"""
    print("\n" + "="*60)
    print("自动下载和压缩功能测试".center(60))
    print("="*60)
    print()
    
    # 检查PIL
    try:
        from PIL import Image
        print("✅ PIL库已安装\n")
    except ImportError:
        print("❌ PIL库未安装")
        print("正在安装...")
        os.system("pip install Pillow")
        print("请重新运行此脚本")
        return
    
    # 测试本地图片
    try:
        test_local_image()
    except Exception as e:
        print(f"❌ 本地图片测试失败: {e}")
    
    # 测试网络图片
    try:
        test_url_image()
    except Exception as e:
        print(f"❌ 网络图片测试失败: {e}")
    
    print("\n" + "="*60)
    print("测试完成".center(60))
    print("="*60)


if __name__ == "__main__":
    main()
