#!/usr/bin/env python3
"""
SwarmSearch CLI - 命令行交互界面

提供交互式的研究查询、模型选择、历史记录管理等功能。
"""

import os
import sys
import json
import asyncio
import argparse
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from src.swarm_research import SwarmResearch, research
from config.settings import KEYS_CONFIG, AppConfig


# 默认配置
DEFAULT_MODEL = "qwen-max"
HISTORY_FILE = Path.home() / ".swarmsearch_history.json"
CONFIG_FILE = Path.home() / ".swarmsearch_config.json"


class Colors:
    """终端颜色"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_banner():
    """打印欢迎横幅"""
    banner = f"""
{Colors.OKCYAN}{Colors.BOLD}
╭──────────────────────────────────────────────────────────────╮
│                                                              │
│   🐝 SwarmSearch - 多智能体深度研究系统                      │
│                                                              │
│   基于蜂群代理模式的智能研究助手                            │
│                                                              │
╰──────────────────────────────────────────────────────────────╯
{Colors.ENDC}
"""
    print(banner)


def print_help():
    """打印帮助信息"""
    help_text = f"""
{Colors.BOLD}可用命令:{Colors.ENDC}

  {Colors.OKGREEN}/model{Colors.ENDC}              - 选择或切换模型
  {Colors.OKGREEN}/models{Colors.ENDC}             - 列出所有可用模型
  {Colors.OKGREEN}/history{Colors.ENDC}            - 查看研究历史
  {Colors.OKGREEN}/config{Colors.ENDC}            - 查看当前配置
  {Colors.OKGREEN}/save{Colors.ENDC}              - 保存最后一次研究报告
  {Colors.OKGREEN}/help{Colors.ENDC}              - 显示帮助信息
  {Colors.OKGREEN}/quit{Colors.ENDC} 或 {Colors.OKGREEN}/exit{Colors.ENDC}  - 退出程序

{Colors.BOLD}使用提示:{Colors.ENDC}

• 直接输入问题开始研究
• 使用 /model 命令切换不同的 AI 模型
• 研究报告会自动保存到 history
"""
    print(help_text)


def load_history() -> List[Dict[str, Any]]:
    """加载研究历史"""
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(history: List[Dict[str, Any]]):
    """保存研究历史"""
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"{Colors.WARNING}警告: 无法保存历史记录: {e}{Colors.ENDC}")


def load_config() -> Dict[str, Any]:
    """加载配置"""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {"default_model": DEFAULT_MODEL}


def save_config(config: Dict[str, Any]):
    """保存配置"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"{Colors.WARNING}警告: 无法保存配置: {e}{Colors.ENDC}")


def list_available_models() -> List[str]:
    """列出所有可用的模型"""
    if KEYS_CONFIG:
        return list(KEYS_CONFIG.keys())
    return []


def get_model_display_name(model_name: str) -> str:
    """获取模型的显示名称"""
    model_display_names = {
        "deepseek-r1": "DeepSeek R1",
        "qwen-max": "通义千问 Max",
        "qwen-plus": "通义千问 Plus",
        "qwen-turbo": "通义千问 Turbo",
        "qwen-long": "通义千问 Long",
        "glm-4-plus": "智谱 GLM-4 Plus",
        "gemini-2.0-flash": "Gemini 2.0 Flash",
        "doubao-1-5-thinking-pro-250415": "豆包 1.5 Thinking Pro",
        "doubao-1-5-pro-32k-250115": "豆包 1.5 Pro",
        "ernie-x1-turbo-32k": "文心 X1 Turbo",
        "ernie-4.5-turbo-128k": "文心 4.5 Turbo",
        "ernie-4.0-8k": "文心 4.0",
        "ernie-4.0-turbo-128k": "文心 4.0 Turbo",
        "ernie-speed-128k": "文心 Speed",
    }
    return model_display_names.get(model_name, model_name)


class SwarmSearchCLI:
    """SwarmSearch 命令行交互界面"""

    def __init__(self):
        self.current_model = DEFAULT_MODEL
        self.last_result = None
        self.config = load_config()
        self.history = load_history()

        # 加载保存的默认模型
        if "default_model" in self.config:
            self.current_model = self.config["default_model"]

    async def run(self):
        """运行 CLI 主循环"""
        print_banner()

        # 检查可用模型
        available_models = list_available_models()
        if not available_models:
            print(f"{Colors.WARNING}警告: 未找到任何模型配置。请检查 keys.json 文件。{Colors.ENDC}")
        else:
            print(f"{Colors.OKGREEN}✓ 已加载 {len(available_models)} 个模型{Colors.ENDC}")

        print(f"\n{Colors.OKCYAN}当前模型: {get_model_display_name(self.current_model)}{Colors.ENDC}")
        print(f"\n输入 {Colors.BOLD}/help{Colors.ENDC} 查看可用命令，或直接输入问题进行研究\n")

        while True:
            try:
                # 获取用户输入
                user_input = input(f"{Colors.BOLD}SwarmSearch>{Colors.ENDC} ").strip()

                if not user_input:
                    continue

                # 处理命令
                if user_input.startswith("/"):
                    should_continue = await self.handle_command(user_input)
                    if not should_continue:
                        break
                else:
                    # 执行研究
                    await self.do_research(user_input)

            except KeyboardInterrupt:
                print(f"\n\n{Colors.OKCYAN}再见！{Colors.ENDC}")
                break
            except Exception as e:
                print(f"{Colors.FAIL}错误: {e}{Colors.ENDC}")

    async def handle_command(self, command: str) -> bool:
        """处理命令，返回是否继续运行"""
        parts = command.split()
        cmd = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []

        if cmd in ["/quit", "/exit", "/q"]:
            print(f"{Colors.OKCYAN}再见！{Colors.ENDC}")
            return False

        elif cmd == "/help":
            print_help()

        elif cmd == "/models":
            self.list_models()

        elif cmd == "/model":
            if args:
                self.switch_model(args[0])
            else:
                print(f"{Colors.OKCYAN}当前模型: {get_model_display_name(self.current_model)}{Colors.ENDC}")
                print(f"使用 /model <模型名> 切换模型")

        elif cmd == "/history":
            self.show_history()

        elif cmd == "/config":
            self.show_config()

        elif cmd == "/save":
            self.save_last_report()

        elif cmd == "/clear":
            os.system("cls" if os.name == "nt" else "clear")
            print_banner()

        else:
            print(f"{Colors.WARNING}未知命令: {cmd}，输入 /help 查看可用命令{Colors.ENDC}")

        return True

    def list_models(self):
        """列出所有可用模型"""
        models = list_available_models()
        if not models:
            print(f"{Colors.WARNING}未找到可用模型，请检查 keys.json 文件{Colors.ENDC}")
            return

        print(f"\n{Colors.BOLD}可用模型列表:{Colors.ENDC}\n")
        for i, model in enumerate(models, 1):
            display_name = get_model_display_name(model)
            current = f" {Colors.OKGREEN}← 当前{Colors.ENDC}" if model == self.current_model else ""
            print(f"  {i:2}. {Colors.OKCYAN}{model}{Colors.ENDC} - {display_name}{current}")
        print()

    def switch_model(self, model_name: str):
        """切换模型"""
        available_models = list_available_models()

        # 检查是否为数字索引
        try:
            idx = int(model_name) - 1
            if 0 <= idx < len(available_models):
                model_name = available_models[idx]
            else:
                print(f"{Colors.FAIL}无效的模型索引: {model_name}{Colors.ENDC}")
                return
        except ValueError:
            pass  # 不是数字，继续按名称查找

        if model_name not in available_models:
            print(f"{Colors.FAIL}未知模型: {model_name}{Colors.ENDC}")
            print(f"使用 /models 查看可用模型")
            return

        self.current_model = model_name
        self.config["default_model"] = model_name
        save_config(self.config)

        print(f"{Colors.OKGREEN}✓ 已切换到模型: {get_model_display_name(model_name)}{Colors.ENDC}")

    def show_history(self):
        """显示研究历史"""
        if not self.history:
            print(f"{Colors.WARNING}暂无研究历史{Colors.ENDC}")
            return

        print(f"\n{Colors.BOLD}研究历史:{Colors.ENDC}\n")
        for i, item in enumerate(reversed(self.history[-20:]), 1):
            timestamp = item.get("timestamp", "未知时间")
            query = item.get("query", "无查询内容")[:50]
            status = item.get("status", "未知")
            status_color = Colors.OKGREEN if status == "completed" else Colors.FAIL

            print(f"  {i}. [{timestamp}] {query}... [{status_color}{status}{Colors.ENDC}]")
        print()

    def show_config(self):
        """显示当前配置"""
        print(f"\n{Colors.BOLD}当前配置:{Colors.ENDC}\n")
        print(f"  当前模型: {Colors.OKCYAN}{get_model_display_name(self.current_model)}{Colors.ENDC}")
        print(f"  模型ID: {Colors.OKCYAN}{self.current_model}{Colors.ENDC}")

        # 显示模型配置
        if KEYS_CONFIG and self.current_model in KEYS_CONFIG:
            config = KEYS_CONFIG[self.current_model]
            print(f"  API Base: {Colors.OKCYAN}{config.get('base_url', 'N/A')}{Colors.ENDC}")

        print(f"  历史记录数: {len(self.history)}")
        print()

    def save_last_report(self):
        """保存最后一次研究报告"""
        if not self.last_result or self.last_result.get("status") != "completed":
            print(f"{Colors.WARNING}没有可保存的完整研究报告{Colors.ENDC}")
            return

        report = self.last_result.get("report", {})
        if not report or not report.get("markdown"):
            print(f"{Colors.WARNING}报告内容为空{Colors.ENDC}")
            return

        # 生成文件名
        query = self.last_result.get("query", "research")[:30]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_query = "".join(c for c in query if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"report_{safe_query}_{timestamp}.md"

        try:
            with open(filename, "w", encoding="utf-8") as f:
                f.write(report["markdown"])
            print(f"{Colors.OKGREEN}✓ 报告已保存: {filename}{Colors.ENDC}")
        except Exception as e:
            print(f"{Colors.FAIL}✗ 保存失败: {e}{Colors.ENDC}")

    async def do_research(self, query: str):
        """执行研究"""
        print(f"\n{Colors.OKCYAN}🔍 开始研究: {query}{Colors.ENDC}\n")
        print(f"{Colors.OKCYAN}使用模型: {get_model_display_name(self.current_model)}{Colors.ENDC}\n")

        try:
            # 使用当前选择的模型
            swarm = SwarmResearch()

            # 执行研究
            result = await swarm.research(
                query=query,
                max_iterations=10,
                verbose=True
            )

            self.last_result = result

            # 保存到历史
            history_item = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "query": query,
                "model": self.current_model,
                "status": result.get("status", "unknown"),
            }
            self.history.append(history_item)
            save_history(self.history)

            # 显示结果
            if result["status"] == "completed":
                print(f"\n{Colors.OKGREEN}✅ 研究完成!{Colors.ENDC}\n")
                report = result.get("report", {})
                if report:
                    print(f"{Colors.OKCYAN}报告统计:{Colors.ENDC}")
                    print(f"  - 标题: {report.get('title', 'N/A')}")
                    print(f"  - 章节数: {report.get('statistics', {}).get('sections_count', 0)}")
                    print(f"  - 字数: {report.get('word_count', 0):,}")
                    print()
                    print(f"{Colors.OKCYAN}使用 /save 命令保存完整报告{Colors.ENDC}")
            else:
                print(f"\n{Colors.FAIL}❌ 研究失败: {result.get('error', '未知错误')}{Colors.ENDC}\n")

        except Exception as e:
            print(f"\n{Colors.FAIL}❌ 执行错误: {e}{Colors.ENDC}\n")
            import traceback
            traceback.print_exc()


def run_interactive():
    """运行交互式 CLI"""
    cli = SwarmSearchCLI()
    asyncio.run(cli.run())


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description="SwarmSearch - 多智能体深度研究系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                          # 启动交互式界面
  %(prog)s -q "量子计算最新进展"     # 直接执行查询
  %(prog)s -m qwen-max              # 使用指定模型
  %(prog)s --list-models            # 列出所有可用模型
        """
    )

    parser.add_argument(
        "-q", "--query",
        help="直接执行查询（不进入交互模式）"
    )

    parser.add_argument(
        "-m", "--model",
        default=DEFAULT_MODEL,
        help=f"选择模型（默认: {DEFAULT_MODEL}）"
    )

    parser.add_argument(
        "--list-models",
        action="store_true",
        help="列出所有可用模型"
    )

    parser.add_argument(
        "-o", "--output",
        help="输出文件路径（仅用于直接查询模式）"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细输出"
    )

    args = parser.parse_args()

    # 列出模型
    if args.list_models:
        print(f"\n{Colors.BOLD}可用模型列表:{Colors.ENDC}\n")
        models = list_available_models()
        for i, model in enumerate(models, 1):
            display_name = get_model_display_name(model)
            print(f"  {i:2}. {Colors.OKCYAN}{model}{Colors.ENDC}")
            print(f"      └─ {display_name}")
        print()
        return

    # 直接查询模式
    if args.query:
        print_banner()
        print(f"{Colors.OKCYAN}使用模型: {get_model_display_name(args.model)}{Colors.ENDC}\n")

        # 切换模型配置
        import config.settings as settings
        settings.DEFAULT_MODEL = args.model

        # 执行研究
        result = research(args.query, max_iterations=10, verbose=args.verbose)

        # 保存到文件
        if args.output and result.get("status") == "completed":
            report = result.get("report", {})
            if report and report.get("markdown"):
                with open(args.output, "w", encoding="utf-8") as f:
                    f.write(report["markdown"])
                print(f"\n{Colors.OKGREEN}✓ 报告已保存: {args.output}{Colors.ENDC}")

        return

    # 交互模式
    run_interactive()


if __name__ == "__main__":
    main()
