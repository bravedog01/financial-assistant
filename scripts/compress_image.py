#!/usr/bin/env python3
"""
快速压缩图片脚本
专门用于压缩发票图片，解决模型大小限制问题
"""
import os
import sys
from pathlib import Path


def compress_for_invoice(input_path: str, output_path: str = None) -> str:
    """
    压缩发票图片
    
    Args:
        input_path: 输入图片路径
        output_path: 输出路径（可选）
    
    Returns:
        压缩后的图片路径
    """
    # 导入压缩工具
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from utils.image_compressor import compress_image_pil
    
    # 设置默认输出路径
    if not output_path:
        input_file = Path(input_path)
        output_path = str(input_file.parent / f"{input_file.stem}_compressed.jpg")
    
    # 压缩图片
    success, message = compress_image_pil(
        input_path,
        output_path,
        max_size_mb=9.0,  # 留1MB余量
        max_width=2048,
        max_height=2048,
        quality=85
    )
    
    if success:
        return output_path
    else:
        raise Exception(message)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python compress_image.py <输入图片> [输出路径]")
        print("\n示例:")
        print("  python compress_image.py invoice.jpg")
        print("  python compress_image.py invoice.jpg invoice_small.jpg")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    print("\n" + "="*60)
    print("发票图片压缩工具".center(60))
    print("="*60 + "\n")
    
    try:
        result = compress_for_invoice(input_file, output_file)
        print(f"\n✅ 压缩成功!")
        print(f"📁 输出文件: {result}")
        print(f"\n💡 现在可以使用压缩后的图片进行发票识别:")
        print(f"   识别发票 {result}")
    except Exception as e:
        print(f"\n❌ 压缩失败: {str(e)}")
        sys.exit(1)
