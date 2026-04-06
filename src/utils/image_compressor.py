"""
图片压缩工具
用于压缩图片大小，解决模型输入限制问题
"""
import os
import sys
from pathlib import Path
from typing import Tuple, Optional
import io


def compress_image_pil(
    input_path: str,
    output_path: str,
    max_size_mb: float = 10.0,
    max_width: int = 2048,
    max_height: int = 2048,
    quality: int = 85
) -> Tuple[bool, str]:
    """
    使用PIL压缩图片
    
    Args:
        input_path: 输入图片路径
        output_path: 输出图片路径
        max_size_mb: 最大文件大小（MB）
        max_width: 最大宽度
        max_height: 最大高度
        quality: JPEG质量（1-100）
    
    Returns:
        (是否成功, 消息)
    """
    try:
        from PIL import Image
        
        # 打开图片
        img = Image.open(input_path)
        
        # 获取原始信息
        original_size = os.path.getsize(input_path) / (1024 * 1024)  # MB
        original_mode = img.mode
        original_format = img.format or 'JPEG'
        
        print(f"📷 原始图片信息:")
        print(f"   - 大小: {original_size:.2f} MB")
        print(f"   - 尺寸: {img.size[0]} x {img.size[1]}")
        print(f"   - 格式: {original_format}")
        print(f"   - 模式: {original_mode}")
        print()
        
        # 转换为RGB（如果需要）
        if img.mode in ('RGBA', 'LA', 'P'):
            # 创建白色背景
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # 调整尺寸
        width, height = img.size
        if width > max_width or height > max_height:
            # 计算缩放比例
            ratio = min(max_width / width, max_height / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            
            print(f"🔄 调整尺寸: {width}x{height} -> {new_width}x{new_height}")
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 创建输出目录
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 尝试不同的质量设置直到满足大小要求
        current_quality = quality
        max_attempts = 10
        
        for attempt in range(max_attempts):
            # 保存图片
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=current_quality, optimize=True)
            
            # 检查大小
            compressed_size = len(buffer.getvalue()) / (1024 * 1024)  # MB
            
            if compressed_size <= max_size_mb:
                # 写入文件
                with open(output_path, 'wb') as f:
                    f.write(buffer.getvalue())
                
                print(f"✅ 压缩成功!")
                print(f"   - 输出大小: {compressed_size:.2f} MB")
                print(f"   - 压缩比例: {(1 - compressed_size/original_size)*100:.1f}%")
                print(f"   - JPEG质量: {current_quality}")
                print(f"   - 输出路径: {output_path}")
                
                return True, f"压缩成功，大小从 {original_size:.2f}MB 减小到 {compressed_size:.2f}MB"
            else:
                # 降低质量继续尝试
                current_quality -= 5
                if current_quality < 20:
                    break
        
        # 如果还是太大，尝试更激进的压缩
        print(f"⚠️  图片仍然过大 ({compressed_size:.2f} MB)，尝试更激进的压缩...")
        
        # 进一步缩小尺寸
        ratio = 0.5
        new_width = int(img.size[0] * ratio)
        new_height = int(img.size[1] * ratio)
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 保存
        img.save(output_path, format='JPEG', quality=60, optimize=True)
        final_size = os.path.getsize(output_path) / (1024 * 1024)
        
        print(f"✅ 压缩完成（激进模式）")
        print(f"   - 输出大小: {final_size:.2f} MB")
        print(f"   - 输出路径: {output_path}")
        
        return True, f"压缩成功（激进模式），大小从 {original_size:.2f}MB 减小到 {final_size:.2f}MB"
        
    except ImportError:
        return False, "PIL库未安装，请运行: pip install Pillow"
    except Exception as e:
        return False, f"压缩失败: {str(e)}"


def compress_image_online(
    input_path: str,
    output_path: str,
    max_size_mb: float = 10.0
) -> Tuple[bool, str]:
    """
    使用在线API压缩图片（备选方案）
    
    Args:
        input_path: 输入图片路径
        output_path: 输出图片路径
        max_size_mb: 最大文件大小（MB）
    
    Returns:
        (是否成功, 消息)
    """
    try:
        import requests
        
        # 这里可以使用第三方图片压缩API
        # 例如: TinyPNG, Kraken.io等
        # 由于需要API key，这里仅作为示例
        
        return False, "在线压缩需要配置API key，建议使用本地压缩"
        
    except Exception as e:
        return False, f"在线压缩失败: {str(e)}"


def get_image_info(image_path: str) -> dict:
    """获取图片信息"""
    try:
        from PIL import Image
        
        img = Image.open(image_path)
        
        return {
            'size_mb': os.path.getsize(image_path) / (1024 * 1024),
            'width': img.size[0],
            'height': img.size[1],
            'format': img.format,
            'mode': img.mode
        }
    except Exception as e:
        return {'error': str(e)}


def batch_compress(
    input_dir: str,
    output_dir: str,
    max_size_mb: float = 10.0,
    max_width: int = 2048,
    max_height: int = 2048
):
    """
    批量压缩图片
    
    Args:
        input_dir: 输入目录
        output_dir: 输出目录
        max_size_mb: 最大文件大小（MB）
        max_width: 最大宽度
        max_height: 最大高度
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    
    if not input_path.exists():
        print(f"❌ 输入目录不存在: {input_dir}")
        return
    
    output_path.mkdir(parents=True, exist_ok=True)
    
    # 支持的图片格式
    image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}
    
    # 查找所有图片
    images = []
    for ext in image_extensions:
        images.extend(input_path.glob(f'*{ext}'))
        images.extend(input_path.glob(f'*{ext.upper()}'))
    
    if not images:
        print(f"❌ 未找到图片文件")
        return
    
    print(f"📁 找到 {len(images)} 张图片\n")
    
    # 压缩每张图片
    success_count = 0
    failed_count = 0
    
    for i, img_path in enumerate(images, 1):
        print(f"[{i}/{len(images)}] 处理: {img_path.name}")
        
        output_file = output_path / f"{img_path.stem}_compressed.jpg"
        
        success, message = compress_image_pil(
            str(img_path),
            str(output_file),
            max_size_mb,
            max_width,
            max_height
        )
        
        if success:
            success_count += 1
        else:
            print(f"   ❌ {message}")
            failed_count += 1
        
        print()
    
    # 总结
    print("="*60)
    print(f"✅ 成功: {success_count}")
    print(f"❌ 失败: {failed_count}")
    print(f"📁 输出目录: {output_dir}")
    print("="*60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='图片压缩工具')
    parser.add_argument('input', help='输入图片路径或目录')
    parser.add_argument('-o', '--output', help='输出路径或目录')
    parser.add_argument('-s', '--max-size', type=float, default=10.0, help='最大文件大小(MB)，默认10MB')
    parser.add_argument('-w', '--max-width', type=int, default=2048, help='最大宽度，默认2048')
    parser.add_argument('-h', '--max-height', type=int, default=2048, help='最大高度，默认2048')
    parser.add_argument('-q', '--quality', type=int, default=85, help='JPEG质量(1-100)，默认85')
    parser.add_argument('-b', '--batch', action='store_true', help='批量处理目录')
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("图片压缩工具".center(60))
    print("="*60 + "\n")
    
    # 检查PIL
    try:
        from PIL import Image
        print("✅ PIL库已安装\n")
    except ImportError:
        print("❌ PIL库未安装")
        print("请运行: pip install Pillow\n")
        return
    
    input_path = Path(args.input)
    
    if not input_path.exists():
        print(f"❌ 输入路径不存在: {args.input}\n")
        return
    
    # 批量处理
    if args.batch or input_path.is_dir():
        output_dir = args.output or str(input_path.parent / f"{input_path.name}_compressed")
        batch_compress(
            str(input_path),
            output_dir,
            args.max_size,
            args.max_width,
            args.max_height
        )
        return
    
    # 单个文件处理
    if not args.output:
        # 自动生成输出文件名
        output_path = input_path.parent / f"{input_path.stem}_compressed.jpg"
    else:
        output_path = Path(args.output)
    
    print(f"输入文件: {args.input}")
    print(f"输出文件: {str(output_path)}")
    print(f"最大大小: {args.max_size} MB")
    print(f"最大尺寸: {args.max_width} x {args.max_height}")
    print(f"JPEG质量: {args.quality}")
    print()
    
    success, message = compress_image_pil(
        str(input_path),
        str(output_path),
        args.max_size,
        args.max_width,
        args.max_height,
        args.quality
    )
    
    print()
    if success:
        print(f"✅ {message}")
    else:
        print(f"❌ {message}")


if __name__ == "__main__":
    main()
