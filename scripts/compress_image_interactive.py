#!/usr/bin/env python3
"""
图片压缩交互式工具
帮助用户快速压缩图片以满足模型输入限制（10MB）
"""
import os
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from utils.image_compressor import compress_image_pil, get_image_info


def print_banner():
    """打印横幅"""
    banner = """
╔════════════════════════════════════════════════════════════╗
║              图片压缩工具 - 解决模型输入限制                ║
║                   限制：10MB | 输出：JPEG                  ║
╚════════════════════════════════════════════════════════════╝
"""
    print(banner)


def compress_interactive():
    """交互式压缩"""
    print_banner()
    
    # 检查PIL库
    try:
        from PIL import Image
        print("✅ PIL库已安装\n")
    except ImportError:
        print("❌ PIL库未安装")
        print("\n正在安装PIL库...")
        os.system("pip install Pillow")
        print("\n请重新运行此脚本")
        return
    
    # 获取输入文件
    print("请输入图片路径（支持拖拽文件到终端）：")
    input_path = input().strip().strip('"').strip("'")
    
    if not input_path:
        print("❌ 未输入图片路径")
        return
    
    input_path = Path(input_path)
    
    if not input_path.exists():
        print(f"❌ 文件不存在: {input_path}")
        return
    
    # 显示原始信息
    print("\n" + "="*60)
    print("📷 原始图片信息")
    print("="*60)
    
    info = get_image_info(str(input_path))
    
    if 'error' in info:
        print(f"❌ 无法读取图片: {info['error']}")
        return
    
    print(f"文件大小：{info['size_mb']:.2f} MB")
    print(f"图片尺寸：{info['width']} x {info['height']}")
    print(f"图片格式：{info['format']}")
    print(f"颜色模式：{info['mode']}")
    
    # 检查是否需要压缩
    if info['size_mb'] <= 10.0:
        print(f"\n✅ 图片大小正常（{info['size_mb']:.2f} MB ≤ 10 MB），无需压缩")
        
        choice = input("\n是否仍要压缩？（y/n）: ").strip().lower()
        if choice != 'y':
            print("已取消")
            return
    
    # 获取输出路径
    print("\n" + "="*60)
    print("配置压缩参数")
    print("="*60)
    
    # 默认输出路径
    default_output = input_path.parent / f"{input_path.stem}_compressed.jpg"
    
    output_path = input(f"输出路径（默认: {default_output}）: ").strip()
    if not output_path:
        output_path = str(default_output)
    
    # 压缩参数
    max_size_mb = 9.5  # 留0.5MB余量
    max_width = 2048
    max_height = 2048
    quality = 85
    
    print(f"\n压缩配置：")
    print(f"- 目标大小：≤ {max_size_mb} MB")
    print(f"- 最大尺寸：{max_width} x {max_height}")
    print(f"- JPEG质量：{quality}")
    
    # 开始压缩
    print("\n" + "="*60)
    print("🔄 开始压缩...")
    print("="*60 + "\n")
    
    success, message = compress_image_pil(
        str(input_path),
        str(output_path),
        max_size_mb=max_size_mb,
        max_width=max_width,
        max_height=max_height,
        quality=quality
    )
    
    print("\n" + "="*60)
    if success:
        print(f"✅ {message}")
        print(f"\n📁 压缩后的文件：{output_path}")
        
        # 验证压缩后的文件
        new_info = get_image_info(str(output_path))
        print(f"\n压缩后信息：")
        print(f"- 文件大小：{new_info['size_mb']:.2f} MB")
        print(f"- 图片尺寸：{new_info['width']} x {new_info['height']}")
        
        print("\n✅ 您现在可以使用压缩后的图片进行发票识别！")
        print(f"\n使用方式：")
        print(f"1. 上传到图床获取URL")
        print(f"2. 或使用本地路径：{output_path}")
    else:
        print(f"❌ {message}")
    
    print("="*60)


def batch_compress_interactive():
    """批量压缩"""
    print_banner()
    
    print("📁 批量压缩模式")
    print("\n请输入图片目录路径：")
    input_dir = input().strip().strip('"').strip("'")
    
    if not input_dir:
        print("❌ 未输入目录路径")
        return
    
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"❌ 目录不存在: {input_dir}")
        return
    
    if not input_path.is_dir():
        print(f"❌ 不是目录: {input_dir}")
        return
    
    # 输出目录
    default_output = input_path.parent / f"{input_path.name}_compressed"
    output_dir = input(f"\n输出目录（默认: {default_output}）: ").strip()
    if not output_dir:
        output_dir = str(default_output)
    
    from utils.image_compressor import batch_compress
    
    batch_compress(
        str(input_path),
        str(output_dir),
        max_size_mb=9.5,
        max_width=2048,
        max_height=2048
    )


def main():
    """主函数"""
    print_banner()
    
    print("请选择模式：")
    print("1. 单个图片压缩")
    print("2. 批量压缩目录")
    print("3. 退出")
    
    choice = input("\n请输入选项 (1-3): ").strip()
    
    if choice == "1":
        compress_interactive()
    elif choice == "2":
        batch_compress_interactive()
    else:
        print("👋 再见！")


if __name__ == "__main__":
    main()
