#!/usr/bin/env python3
"""
SwarmSearch - 增强版命令行界面

提供美观的交互式研究界面，支持模型选择、实时进度、报告显示等功能。
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

# 修复 Windows 终端编码问题
if sys.platform == 'win32':
    import io
    # 尝试将标准输出设置为 UTF-8 编码
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from src.swarm_research import SwarmResearch
from src.utils.env_loader import apply_keys_to_env, bootstrap_env, load_keys_json
from src.utils.report_formatter import ReportFormatter

bootstrap_env()


# ==================== 终端颜色和样式 ====================

class Colors:
    """终端颜色定义"""
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    BRIGHT_BLACK = '\033[90m'
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'

    # 样式
    BOLD = '\033[1m'
    DIM = '\033[2m'
    ITALIC = '\033[3m'
    UNDERLINE = '\033[4m'
    BLINK = '\033[5m'
    REVERSE = '\033[7m'

    # 重置
    RESET = '\033[0m'


class Icons:
    """图标定义 (ASCII 版本，兼容 Windows GBK 终端)"""
    BEE = '[*]'
    SEARCH = '[?]'
    BOOK = '[#]'
    LIGHTBULB = '[!]'
    CHECK = '[+]'
    CROSS = '[x]'
    STAR = '[*]'
    ARROW = '->'
    GEAR = '[o]'
    CLOCK = '[t]'
    CHART = '[%]'
    FOLDER = '[f]'
    WRENCH = '[w]'
    WARNING = '[!]'
    INFO = '[i]'


def clear_screen():
    """清空屏幕 - 使用ANSI转义码避免os.system开销"""
    print('\033[2J\033[H', end='', flush=True)


def print_separator(char='─', length=80, color=Colors.BRIGHT_CYAN):
    """打印分隔线"""
    print(f"{color}{char * length}{Colors.RESET}")


def print_header():
    """打印主标题"""
    print(f"""
{Colors.BRIGHT_YELLOW}{Colors.BOLD}
    ╭──────────────────────────────────────────────────────────────╮
    │                                                          │
    │   {Icons.BEE}  SwarmSearch - 多智能体深度研究系统                │
    │                                                          │
    │   基于蜂群代理模式的智能研究助手                        │
    │                                                          │
    ╰──────────────────────────────────────────────────────────────╯
{Colors.RESET}
""")


def print_menu():
    """打印菜单"""
    print(f"""
{Colors.BRIGHT_CYAN}{Colors.BOLD}可用命令:{Colors.RESET}

  {Colors.BRIGHT_GREEN}1{Colors.RESET} - 开始新研究
  {Colors.BRIGHT_GREEN}2{Colors.RESET} - 查看研究历史
  {Colors.BRIGHT_GREEN}3{Colors.RESET} - 设置研究参数
  {Colors.BRIGHT_GREEN}4{Colors.RESET} - 导出报告
  {Colors.BRIGHT_GREEN}5{Colors.RESET} - 帮助信息
  {Colors.BRIGHT_GREEN}0{Colors.RESET} - 退出程序

{Colors.DIM}提示: 输入数字选择功能，或直接输入问题开始研究{Colors.RESET}
""")


def print_research_settings(settings: Dict[str, Any]):
    """打印研究设置"""
    mode_label = "简短搜索 (并行)" if settings.get('research_mode') == 'quick' else "深度研究 (串行)"
    print(f"""
{Colors.BRIGHT_MAGENTA}{Colors.BOLD}[o] 当前设置:{Colors.RESET}

  {Icons.GEAR} 最大迭代次数: {Colors.BRIGHT_CYAN}{settings.get('max_iterations', 15)}{Colors.RESET}
  {Icons.GEAR} 模型提供商:   {Colors.BRIGHT_CYAN}{settings.get('provider', 'alibaba')}{Colors.RESET}
  {Icons.GEAR} 模型名称:      {Colors.BRIGHT_CYAN}{settings.get('model', 'qwen3.5-plus')}{Colors.RESET}
  {Icons.GEAR} 输出格式:       {Colors.BRIGHT_CYAN}{settings.get('output_format', 'markdown')}{Colors.RESET}
  {Icons.GEAR} 研究模式:       {Colors.BRIGHT_CYAN}{mode_label}{Colors.RESET}
""")


def print_research_progress(logs: List[Dict[str, Any]]):
    """打印研究进度"""
    print(f"\n{Colors.BRIGHT_CYAN}{Colors.BOLD}[%] 研究进度:{Colors.RESET}\n")
    for log in logs[-10:]:  # 只显示最近10条
        log_type = log.get('type', 'info')
        msg = log.get('message', '')
        if log_type == 'success':
            color = Colors.BRIGHT_GREEN
            icon = Icons.CHECK
        elif log_type == 'warning':
            color = Colors.BRIGHT_YELLOW
            icon = Icons.WARNING
        elif log_type == 'error':
            color = Colors.BRIGHT_RED
            icon = Icons.CROSS
        else:
            color = Colors.BRIGHT_CYAN
            icon = Icons.INFO
        print(f"  {color}{icon} {msg}{Colors.RESET}")


def print_report_summary(results: Dict[str, Any]):
    """打印报告摘要"""
    status = results.get('status', 'unknown')
    report = results.get('report', {})
    stats = report.get('statistics', {})

    print(f"\n")
    print_separator('═')
    print(f"{Colors.BRIGHT_GREEN}{Colors.BOLD}{'[%] 研究完成!'.center(78)}{Colors.RESET}")
    print_separator('═')

    if status == 'completed':
        print(f"""
{Colors.BRIGHT_GREEN}
  {Icons.CHECK} 状态: 完成
  {Icons.CLOCK} 迭代次数: {results.get('iterations', 0)}
  {Icons.BOOK} 报告字数: {report.get('word_count', 0):,}
  {Icons.CHART} 章节数量: {stats.get('sections_count', 0)}
  {Icons.STAR} 置信度: {stats.get('synthesis_confidence', 0):.0%}
{Colors.RESET}
""")
    else:
        print(f"""
{Colors.BRIGHT_RED}
  {Icons.CROSS} 状态: 失败
  {Icons.WARNING} 错误信息: {results.get('error', '未知错误')}
{Colors.RESET}
""")

    print_separator('─')


def display_report_markdown(report: Dict[str, Any]):
    """在终端中显示Markdown报告"""
    markdown = report.get('markdown', '')
    if not markdown:
        print(f"{Colors.BRIGHT_YELLOW}无报告内容{Colors.RESET}")
        return

    print(f"\n{Colors.BRIGHT_CYAN}{Colors.BOLD}[#] 报告内容 (前1500字预览):{Colors.RESET}\n")

    # 简单的Markdown格式化显示
    lines = markdown.split('\n')
    preview_length = 0
    for line in lines:
        if preview_length > 1500:
            break

        # 标题处理
        if line.startswith('# '):
            print(f"\n{Colors.BRIGHT_MAGENTA}{Colors.BOLD}{line[2:]}{Colors.RESET}")
        elif line.startswith('## '):
            print(f"\n{Colors.BRIGHT_CYAN}{Colors.BOLD}{line[3:]}{Colors.RESET}")
        elif line.startswith('### '):
            print(f"\n{Colors.BRIGHT_YELLOW}{Colors.BOLD}{line[4:]}{Colors.RESET}")
        elif line.strip() == '':
            print()
        else:
            print(f"{Colors.WHITE}{line}{Colors.RESET}")

        preview_length += len(line)

    if len(markdown) > 1500:
        print(f"\n{Colors.DIM}... (报告已截断，使用导出功能查看完整内容){Colors.RESET}")


def save_report(results: Dict[str, Any], format_type: str = 'markdown'):
    """保存报告到文件"""
    report = results.get('report', {})
    if not report:
        print(f"{Colors.BRIGHT_YELLOW}没有可保存的报告{Colors.RESET}")
        return

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    if format_type == 'markdown':
        filename = f'research_report_{timestamp}.md'
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report.get('markdown', ''))
            print(f"\n{Colors.BRIGHT_GREEN}{Icons.CHECK} 报告已保存为: {filename}{Colors.RESET}")
        except Exception as e:
            print(f"\n{Colors.BRIGHT_RED}{Icons.CROSS} 保存失败: {e}{Colors.RESET}")

    elif format_type == 'html':
        filename = f'research_report_{timestamp}.html'
        try:
            html_content = ReportFormatter.to_html(report)
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"\n{Colors.BRIGHT_GREEN}{Icons.CHECK} HTML报告已保存为: {filename}{Colors.RESET}")
        except Exception as e:
            print(f"\n{Colors.BRIGHT_RED}{Icons.CROSS} 保存失败: {e}{Colors.RESET}")


class ResearchLogger:
    """研究进度日志记录器"""

    def __init__(self):
        self.logs = []

    def info(self, msg: str):
        self.logs.append({'type': 'info', 'message': msg, 'time': datetime.now().isoformat()})

    def success(self, msg: str):
        self.logs.append({'type': 'success', 'message': msg, 'time': datetime.now().isoformat()})

    def warning(self, msg: str):
        self.logs.append({'type': 'warning', 'message': msg, 'time': datetime.now().isoformat()})

    def error(self, msg: str):
        self.logs.append({'type': 'error', 'message': msg, 'time': datetime.now().isoformat()})


class SwarmSearchApp:
    """SwarmSearch 主应用"""

    def __init__(self):
        self.keys_config = load_keys_json()
        self.settings = {
            'max_iterations': 15,
            'provider': os.getenv('LLM_PROVIDER', 'alibaba'),
            'model': os.getenv('LLM_MODEL_KEY', 'qwen3.5-plus'),
            'output_format': 'markdown',
            'research_mode': 'deep'
        }
        self.history: List[Dict[str, Any]] = []
        self.last_results: Optional[Dict[str, Any]] = None
        self._load_history()

    def _load_history(self):
        """加载历史记录"""
        history_file = Path.home() / '.swarmsearch_app_history.json'
        if history_file.exists():
            try:
                with open(history_file, 'r', encoding='utf-8') as f:
                    self.history = json.load(f)
            except Exception:
                pass

    def _save_history(self):
        """保存历史记录"""
        history_file = Path.home() / '.swarmsearch_app_history.json'
        try:
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history[-50:], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    async def do_research(self, query: str):
        """执行研究"""
        logger = ResearchLogger()
        logger.info(f"开始研究: {query[:60]}...")

        try:
            # 设置环境变量
            apply_keys_to_env(
                keys=self.keys_config,
                provider=self.settings['provider'],
                model_key=self.settings['model'],
                overwrite=True,
            )

            logger.info(f"使用模型: {self.settings['provider']}/{self.settings['model']}")

            swarm = SwarmResearch()
            logger.success("SwarmResearch 初始化完成")
            logger.info("开始执行研究...")

            results = await swarm.research(
                query=query,
                max_iterations=self.settings['max_iterations'],
                verbose=False,
                research_mode=self.settings.get('research_mode', 'deep')
            )

            if results.get('status') == 'completed':
                logger.success("研究完成!")
                self.last_results = results

                # 保存到历史
                history_item = {
                    'timestamp': datetime.now().isoformat(),
                    'query': query,
                    'status': 'completed',
                    'report_title': results.get('report', {}).get('title', ''),
                    'word_count': results.get('report', {}).get('word_count', 0)
                }
                self.history.append(history_item)
                self._save_history()
            else:
                logger.error(f"研究失败: {results.get('error', '未知错误')}")

            return results, logger.logs

        except Exception as e:
            logger.error(f"错误: {str(e)}")
            return {
                'status': 'failed',
                'query': query,
                'error': str(e)
            }, logger.logs

    def show_history(self):
        """显示历史记录"""
        if not self.history:
            print(f"\n{Colors.BRIGHT_YELLOW}暂无历史记录{Colors.RESET}\n")
            return

        print(f"\n{Colors.BRIGHT_CYAN}{Colors.BOLD}[#] 研究历史:{Colors.RESET}\n")

        for i, item in enumerate(reversed(self.history[-10:]), 1):
            ts = datetime.fromisoformat(item.get('timestamp', ''))
            query = item.get('query', '')[:50]
            status = item.get('status', 'unknown')
            status_color = Colors.BRIGHT_GREEN if status == 'completed' else Colors.BRIGHT_RED

            print(f"  {Colors.BRIGHT_CYAN}{i}. {Colors.RESET}[{ts.strftime('%Y-%m-%d %H:%M')}]")
            print(f"     {query}...")
            print(f"     状态: {status_color}{status}{Colors.RESET}")
            if item.get('word_count'):
                print(f"     字数: {item['word_count']:,} 字")
            print()

    def settings_menu(self):
        """设置菜单"""
        while True:
            clear_screen()
            print_header()
            print_research_settings(self.settings)

            print(f"""
{Colors.BRIGHT_MAGENTA}{Colors.BOLD}设置选项:{Colors.RESET}

  {Colors.BRIGHT_GREEN}1{Colors.RESET} - 修改最大迭代次数 ({self.settings['max_iterations']})
  {Colors.BRIGHT_GREEN}2{Colors.RESET} - 选择模型提供商
  {Colors.BRIGHT_GREEN}3{Colors.RESET} - 选择模型
  {Colors.BRIGHT_GREEN}4{Colors.RESET} - 切换研究模式 ({'简短搜索' if self.settings.get('research_mode') == 'quick' else '深度研究'})
  {Colors.BRIGHT_GREEN}0{Colors.RESET} - 返回主菜单
""")

            choice = input(f"{Colors.BOLD}选择: {Colors.RESET}").strip()

            if choice == '0':
                break
            elif choice == '1':
                try:
                    new_val = input(f"{Colors.BRIGHT_CYAN}输入最大迭代次数 (5-30): {Colors.RESET}").strip()
                    val = int(new_val)
                    if 5 <= val <= 30:
                        self.settings['max_iterations'] = val
                        print(f"{Colors.BRIGHT_GREEN}{Icons.CHECK} 已设置{Colors.RESET}")
                    else:
                        print(f"{Colors.BRIGHT_RED}请输入5-30之间的数字{Colors.RESET}")
                except ValueError:
                    print(f"{Colors.BRIGHT_RED}无效输入{Colors.RESET}")
                input(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")
            elif choice == '2':
                providers = ['alibaba', 'baidu', 'zhipuai', 'google', 'bytedance']
                print(f"\n{Colors.BRIGHT_CYAN}可用提供商:{Colors.RESET}")
                for i, p in enumerate(providers, 1):
                    current = ' [当前]' if p == self.settings['provider'] else ''
                    print(f"  {i}. {p}{current}")
                try:
                    idx = int(input(f"\n{Colors.BRIGHT_CYAN}选择: {Colors.RESET}")) - 1
                    if 0 <= idx < len(providers):
                        self.settings['provider'] = providers[idx]
                        print(f"{Colors.BRIGHT_GREEN}{Icons.CHECK} 已设置{Colors.RESET}")
                except (ValueError, IndexError):
                    print(f"{Colors.BRIGHT_RED}无效选择{Colors.RESET}")
                input(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")
            elif choice == '3':
                models_by_provider = {
                    'alibaba': ['qwen3.5-plus', 'qwen-flash', 'deepseek-v3.2'],
                    'baidu': ['ernie-speed-128k', 'ernie-4.5-turbo-128k'],
                    'zhipuai': ['GLM-4.7-Flash'],
                    'google': ['gemini-2.5-flash'],
                    'bytedance': ['doubao-seed-1-8-251228', 'doubao-1-5-pro-32k-250115']
                }
                models = models_by_provider.get(self.settings['provider'], ['qwen-flash'])
                print(f"\n{Colors.BRIGHT_CYAN}可用模型:{Colors.RESET}")
                for i, m in enumerate(models, 1):
                    current = ' [当前]' if m == self.settings['model'] else ''
                    print(f"  {i}. {m}{current}")
                try:
                    idx = int(input(f"\n{Colors.BRIGHT_CYAN}选择: {Colors.RESET}")) - 1
                    if 0 <= idx < len(models):
                        self.settings['model'] = models[idx]
                        print(f"{Colors.BRIGHT_GREEN}{Icons.CHECK} 已设置{Colors.RESET}")
                except (ValueError, IndexError):
                    print(f"{Colors.BRIGHT_RED}无效选择{Colors.RESET}")
                input(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")
            elif choice == '4':
                self.settings['research_mode'] = 'quick' if self.settings.get('research_mode') != 'quick' else 'deep'
                mode_label = '简短搜索' if self.settings['research_mode'] == 'quick' else '深度研究'
                print(f"{Colors.BRIGHT_GREEN}{Icons.CHECK} 已切换为: {mode_label}{Colors.RESET}")
                input(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")

    def export_menu(self):
        """导出菜单"""
        if not self.last_results or self.last_results.get('status') != 'completed':
            print(f"\n{Colors.BRIGHT_YELLOW}没有可导出的报告{Colors.RESET}\n")
            return

        print(f"""
{Colors.BRIGHT_MAGENTA}{Colors.BOLD}导出选项:{Colors.RESET}

  {Colors.BRIGHT_GREEN}1{Colors.RESET} - 导出为 Markdown (.md)
  {Colors.BRIGHT_GREEN}2{Colors.RESET} - 导出为 HTML (.html)
  {Colors.BRIGHT_GREEN}3{Colors.RESET} - 在终端显示报告
  {Colors.BRIGHT_GREEN}0{Colors.RESET} - 返回
""")

        choice = input(f"{Colors.BRIGHT}选择: {Colors.RESET}").strip()

        if choice == '1':
            save_report(self.last_results, 'markdown')
        elif choice == '2':
            save_report(self.last_results, 'html')
        elif choice == '3':
            display_report_markdown(self.last_results.get('report', {}))

    def show_help(self):
        """显示帮助"""
        print(f"""
{Colors.BRIGHT_CYAN}{Colors.BOLD}[i] 帮助信息:{Colors.RESET}

{Colors.BRIGHT_YELLOW}关于 SwarmSearch:{Colors.RESET}
  SwarmSearch 是一个多智能体深度研究系统，使用蜂群代理模式进行
  智能研究。系统会自动分解查询、搜索多个来源、验证信息、合成发现，
  并生成全面的研究报告。

{Colors.BRIGHT_YELLOW}使用方法:{Colors.RESET}
  1. 在主菜单输入问题开始研究
  2. 或选择 "1" 然后输入问题
  3. 研究完成后可以导出报告

{Colors.BRIGHT_YELLOW}研究设置:{Colors.RESET}
  - 最大迭代次数: 研究过程中代理切换的最大次数
  - 模型提供商和模型: 选择使用的AI模型

{Colors.BRIGHT_YELLOW}输出格式:{Colors.RESET}
  - Markdown: 纯文本格式，易于编辑
  - HTML: 网页格式，美观易读
""")

    async def run(self):
        """运行主循环"""
        while True:
            clear_screen()
            print_header()
            print_menu()

            try:
                user_input = input(f"{Colors.BOLD}{Icons.BEE} SwarmSearch> {Colors.RESET}").strip()

                if not user_input:
                    continue

                # 检查是否是命令
                if user_input == '0' or user_input.lower() in ['quit', 'exit', 'q']:
                    print(f"\n{Colors.BRIGHT_CYAN}再见！{Icons.BEE}{Colors.RESET}\n")
                    break
                elif user_input == '1':
                    query = input(f"\n{Colors.BRIGHT_CYAN}{Icons.SEARCH} 请输入研究问题: {Colors.RESET}").strip()
                    if query:
                        clear_screen()
                        print_header()
                        print(f"\n{Colors.BRIGHT_YELLOW}{Icons.SEARCH} 研究中，请稍候...{Colors.RESET}\n")
                        results, logs = await self.do_research(query)
                        clear_screen()
                        print_header()
                        print_research_progress(logs)
                        print_report_summary(results)
                        if results.get('status') == 'completed':
                            display_report_markdown(results.get('report', {}))
                        print(f"\n{Colors.DIM}按回车返回主菜单...{Colors.RESET}")
                        input()
                elif user_input == '2':
                    self.show_history()
                    print(f"{Colors.DIM}按回车继续...{Colors.RESET}")
                    input()
                elif user_input == '3':
                    self.settings_menu()
                elif user_input == '4':
                    self.export_menu()
                    if self.last_results:
                        print(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")
                        input()
                elif user_input == '5' or user_input.lower() == 'help':
                    self.show_help()
                    print(f"{Colors.DIM}按回车继续...{Colors.RESET}")
                    input()
                else:
                    # 直接输入问题
                    clear_screen()
                    print_header()
                    print(f"\n{Colors.BRIGHT_YELLOW}{Icons.SEARCH} 研究中，请稍候...{Colors.RESET}\n")
                    results, logs = await self.do_research(user_input)
                    clear_screen()
                    print_header()
                    print_research_progress(logs)
                    print_report_summary(results)
                    if results.get('status') == 'completed':
                        display_report_markdown(results.get('report', {}))
                    print(f"\n{Colors.DIM}按回车返回主菜单...{Colors.RESET}")
                    input()

            except KeyboardInterrupt:
                print(f"\n\n{Colors.BRIGHT_CYAN}再见！{Icons.BEE}{Colors.RESET}\n")
                break
            except Exception as e:
                print(f"\n{Colors.BRIGHT_RED}{Icons.CROSS} 错误: {e}{Colors.RESET}")
                import traceback
                traceback.print_exc()
                print(f"\n{Colors.DIM}按回车继续...{Colors.RESET}")
                input()


def main():
    """主入口"""
    app = SwarmSearchApp()
    asyncio.run(app.run())


if __name__ == "__main__":
    main()
