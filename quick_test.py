"""
快速测试脚本 - 运行简短研究任务并验证报告输出
"""
import asyncio
import sys
import os
import json
import re
from datetime import datetime

# 修复 Windows 终端编码问题
if sys.platform == 'win32':
    import io
    # 尝试将标准输出设置为 UTF-8 编码
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 确保能导入src模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.swarm_research import SwarmResearch

# 安全的打印函数，避免 GBK 编码错误
def safe_print(text):
    """安全打印，处理编码问题"""
    try:
        print(text)
    except UnicodeEncodeError:
        # 如果打印失败，尝试使用 ascii 打印
        ascii_text = text.encode('ascii', errors='replace').decode('ascii')
        print(ascii_text)

# emoji 替代字符（用于 Windows 兼容性）
OK = "[OK]"
FAIL = "[FAIL]"
CHECK_OK = "[v]"
CHECK_FAIL = "[x]"


async def run_quick_test():
    """运行快速研究测试"""
    safe_print("=" * 70)
    safe_print("SwarmSearch 快速集成测试")
    safe_print("=" * 70)
    safe_print("")

    # 使用简单测试查询
    test_query = "Python编程语言的优点是什么"

    safe_print(f"测试查询: {test_query}")
    safe_print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    safe_print("-" * 70)

    try:
        # 初始化SwarmResearch
        swarm = SwarmResearch()

        # 运行研究（限制迭代次数以加快测试）
        results = await swarm.research(
            query=test_query,
            max_iterations=3,  # 减少迭代次数以加快测试
            verbose=True
        )

        safe_print("")
        safe_print("=" * 70)
        safe_print("研究完成!")
        safe_print("=" * 70)

        # 验证报告内容
        report = results.get('report', {})
        markdown_report = report.get('markdown', '')

        safe_print("\n【报告统计】")
        safe_print(f"- 报告标题: {report.get('title', 'N/A')}")
        safe_print(f"- 报告长度: {len(markdown_report)} 字符")
        safe_print(f"- 执行时间: {results.get('execution_time', 'N/A')} 秒")

        safe_print("\n【验证报告质量】")

        # 检查1: 报告不为空
        has_content = len(markdown_report) > 500
        safe_print(f"{CHECK_OK if has_content else CHECK_FAIL} 报告内容足够长 ({len(markdown_report)} 字符)")

        # 检查2: 没有HTML标签
        html_tags_found = re.findall(r'<[^?][a-zA-Z][^\u003e]*>', markdown_report)
        no_html_tags = len(html_tags_found) == 0 or all(tag in ['<p>', '</p>', '<br>', '<br/>'] for tag in html_tags_found[:5])
        safe_print(f"{CHECK_OK if no_html_tags else CHECK_FAIL} 报告中没有意外的HTML标签 ({len(html_tags_found)} 个标签)")
        if html_tags_found and not no_html_tags:
            safe_print(f"       发现的标签: {html_tags_found[:5]}")

        # 检查3: 有实际内容（中文）
        has_chinese = len(re.findall(r'[\u4e00-\u9fff]', markdown_report)) > 10
        safe_print(f"{CHECK_OK if has_chinese else CHECK_FAIL} 报告包含中文内容")

        # 检查4: 有标题结构
        has_headers = bool(re.search(r'^#{1,6}\s+', markdown_report, re.MULTILINE))
        safe_print(f"{CHECK_OK if has_headers else CHECK_FAIL} 报告包含Markdown标题")

        safe_print("\n【报告预览 - 前500字符】")
        safe_print("-" * 70)
        preview = markdown_report[:500].replace('\n', ' ')
        safe_print(preview)
        safe_print("...")
        safe_print("-" * 70)

        # 最终判断
        all_passed = has_content and no_html_tags and has_chinese and has_headers

        safe_print("\n" + "=" * 70)
        if all_passed:
            safe_print("[SUCCESS] 所有检查通过！报告质量良好。")
        else:
            safe_print("[WARNING] 部分检查未通过，请检查报告质量。")
        safe_print("=" * 70)

        return all_passed

    except Exception as e:
        safe_print(f"\n[ERROR] 测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(run_quick_test())
    sys.exit(0 if success else 1)
