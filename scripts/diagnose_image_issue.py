#!/usr/bin/env python3
"""
图片识别问题诊断工具
帮助快速定位和解决图片大小超限问题
"""
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


def print_banner():
    """打印横幅"""
    banner = """
╔════════════════════════════════════════════════════════════╗
║            图片识别问题诊断 - 快速定位与解决                ║
╚════════════════════════════════════════════════════════════╝
"""
    print(banner)


def show_error_analysis():
    """显示错误分析"""
    print("="*60)
    print("📋 错误信息分析")
    print("="*60)
    print()
    print("您遇到的错误：")
    print("❌ API请求失败: The request failed because the size of")
    print("   the input image (13 MiB) exceeds the limit (10 MiB)")
    print()
    print("错误原因：")
    print("  • 模型限制：图片输入 ≤ 10 MB")
    print("  • 您的图片：13 MB")
    print("  • 超出限制：3 MB")
    print()
    print("="*60)
    print()


def show_solution():
    """显示解决方案"""
    print("="*60)
    print("✅ 快速解决方案（3选1）")
    print("="*60)
    print()
    
    print("【方案1】一键修复工具（最简单）⭐⭐⭐⭐⭐")
    print("─" * 60)
    print("python scripts/fix_image_size.py")
    print()
    print("然后：")
    print("  1. 粘贴图片路径或URL")
    print("  2. 等待自动压缩")
    print("  3. 使用压缩后的图片")
    print()
    
    print("【方案2】交互式压缩（可视化）⭐⭐⭐⭐")
    print("─" * 60)
    print("python scripts/compress_image_interactive.py")
    print()
    print("然后：")
    print("  1. 选择单个图片压缩")
    print("  2. 输入图片路径（支持拖拽文件）")
    print("  3. 查看压缩前后对比")
    print()
    
    print("【方案3】命令行快速压缩 ⭐⭐⭐")
    print("─" * 60)
    print("python src/utils/image_compressor.py <图片路径>")
    print()
    print("示例：")
    print("  python src/utils/image_compressor.py invoice.jpg")
    print()
    
    print("="*60)
    print()


def show_workflow():
    """显示工作流程"""
    print("="*60)
    print("🔄 推荐工作流程")
    print("="*60)
    print()
    
    print("情况A：使用网络图片URL")
    print("─" * 60)
    print("步骤：")
    print("  1. 运行: python scripts/fix_image_size.py")
    print("  2. 粘贴URL")
    print("  3. 自动下载并压缩")
    print("  4. 使用本地压缩后的图片")
    print()
    
    print("情况B：使用本地图片")
    print("─" * 60)
    print("步骤：")
    print("  1. 运行: python scripts/fix_image_size.py")
    print("  2. 输入图片路径（或拖拽文件）")
    print("  3. 自动压缩")
    print("  4. 使用压缩后的图片")
    print()
    
    print("情况C：直接使用发票识别（自动压缩）")
    print("─" * 60)
    print("如果使用本地图片，系统会自动压缩：")
    print()
    print("  from tools.invoice_tools import ocr_invoice")
    print("  result = ocr_invoice('/path/to/local/image.jpg')")
    print()
    print("注意：网络图片需要先下载压缩")
    print()
    
    print("="*60)
    print()


def check_system_status():
    """检查系统状态"""
    print("="*60)
    print("🔍 系统状态检查")
    print("="*60)
    print()
    
    # 检查PIL
    try:
        from PIL import Image
        print("✅ PIL库已安装")
    except ImportError:
        print("❌ PIL库未安装")
        print("   解决: pip install Pillow")
        print()
        return False
    
    # 检查压缩工具
    try:
        from utils.image_compressor import compress_image_pil
        print("✅ 图片压缩工具可用")
    except ImportError:
        print("❌ 图片压缩工具不可用")
        print("   检查: src/utils/image_compressor.py")
        return False
    
    # 检查发票工具
    try:
        from tools.invoice_tools import ocr_invoice
        print("✅ 发票识别工具可用")
    except ImportError:
        print("❌ 发票识别工具不可用")
        print("   检查: src/tools/invoice_tools.py")
        return False
    
    print()
    print("✅ 所有系统组件正常")
    print()
    return True


def interactive_diagnosis():
    """交互式诊断"""
    print_banner()
    
    # 显示错误分析
    show_error_analysis()
    
    # 检查系统状态
    if not check_system_status():
        print("⚠️  系统状态异常，请先修复上述问题")
        return
    
    # 显示解决方案
    show_solution()
    
    # 显示工作流程
    show_workflow()
    
    # 询问是否立即修复
    print("="*60)
    print("🚀 立即修复")
    print("="*60)
    print()
    print("是否立即修复您的图片？(y/n): ", end="")
    
    choice = input().strip().lower()
    
    if choice == 'y':
        print()
        os.system("python scripts/fix_image_size.py")
    else:
        print("\n您可以稍后运行以下命令修复：")
        print("  python scripts/fix_image_size.py")
        print()


def main():
    """主函数"""
    interactive_diagnosis()


if __name__ == "__main__":
    main()
