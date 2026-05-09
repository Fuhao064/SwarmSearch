#!/usr/bin/env python3
"""
SwarmSearch CLI/TUI - Multi-Language Version

Supports:
- English and Chinese UI
- Bilingual research reports
- PDF export
- TUI powered by rich
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import queue
import sys
import threading
import time
from typing import Dict, Any, Tuple, Optional, List, Callable
from pathlib import Path

# Fix Windows terminal encoding issues
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from src.swarm_research import SwarmResearch
from src.utils.env_loader import (
    apply_keys_to_env,
    bootstrap_env,
    load_keys_json as shared_load_keys_json,
    resolve_provider_model as shared_resolve_provider_model,
)
from src.utils.report_formatter import ReportFormatter


class I18N:
    """Internationalization support for CLI."""
    
    TEXTS = {
        "en": {
            "title": "SwarmSearch Interactive TUI",
            "new_research": "New research",
            "settings": "Settings",
            "providers": "Providers/models",
            "export": "Export last report",
            "preview": "Preview last report",
            "exit": "Exit",
            "choice": "Select action",
            "query_prompt": "Research query",
            "lang_set": "Language set to English",
            "bilingual_report": "Bilingual report",
            "pdf_export": "PDF export",
            "save_dir": "Save directory",
            "max_iter": "Max iterations",
            "verbose": "Toggle verbose",
            "timeout_search": "Search timeout",
            "timeout_agent": "Specialist timeout",
            "export_now": "Export now?",
            "export_done": "Export completed",
            "no_report": "No report available.",
            "research_summary": "Research Summary",
            "report_preview": "Report Preview",
            "waiting": "Waiting for events...",
            "process": "DeepResearch Process",
            "running": "Running",
            "completed": "Completed",
            "failed": "Failed",
            "status": "Status",
            "words": "Words",
            "sections": "Sections",
            "confidence": "Confidence",
            "elapsed": "Elapsed",
            "last_event": "Last Event",
        },
        "zh": {
            "title": "SwarmSearch 交互式 TUI",
            "new_research": "开启新研究",
            "settings": "系统设置",
            "providers": "模型服务商",
            "export": "导出上一份报告",
            "preview": "预览上一份报告",
            "exit": "退出系统",
            "choice": "请选择操作",
            "query_prompt": "请输入研究课题",
            "lang_set": "语言已切换为中文",
            "bilingual_report": "双语报告 (中英)",
            "pdf_export": "PDF 导出",
            "save_dir": "保存目录",
            "max_iter": "最大迭代次数",
            "verbose": "详细模式开关",
            "timeout_search": "搜索超时时间",
            "timeout_agent": "代理执行超时时间",
            "export_now": "现在导出报告吗？",
            "export_done": "导出完成",
            "no_report": "没有可用的报告。",
            "research_summary": "研究结果摘要",
            "report_preview": "报告预览",
            "waiting": "正在等待事件...",
            "process": "深度研究进程",
            "running": "正在运行",
            "completed": "已完成",
            "failed": "失败",
            "status": "状态",
            "words": "字数",
            "sections": "章节",
            "confidence": "置信度",
            "elapsed": "已用时间",
            "last_event": "最近事件",
        }
    }

    def __init__(self, lang: str = "en"):
        self.lang = lang if lang in self.TEXTS else "en"

    def get(self, key: str) -> str:
        return self.TEXTS[self.lang].get(key, key)

    def set_lang(self, lang: str):
        if lang in self.TEXTS:
            self.lang = lang


async def execute_research(
    query: str,
    keys: Dict[str, Any],
    provider: str,
    model_key: str,
    max_iterations: int,
    verbose: bool,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    generate_bilingual: bool = False,
    research_mode: str = "deep",
) -> Tuple[Dict[str, Any], List[str]]:
    # Apply keys to environment
    apply_keys_to_env(keys=keys, provider=provider, model_key=model_key, overwrite=True)

    swarm = SwarmResearch()
    results = await swarm.research(
        query=query,
        max_iterations=max_iterations,
        verbose=verbose,
        progress_callback=progress_callback,
        enable_visualization=True,
        visualization_output_dir="reports",
        metadata={
            "generate_bilingual": generate_bilingual
        },
        research_mode=research_mode
    )
    return results, []


class SwarmSearchTUI:
    """Interactive graphical command line experience using rich."""

    def __init__(self, keys: Dict[str, Any], lang: str = "en"):
        from rich.console import Console
        self.console = Console()
        self.keys = keys
        self.providers = keys.get("providers", {})
        self.provider, self.model = shared_resolve_provider_model(keys, None, None)
        self.max_iterations = 15
        self.verbose = False
        self.output = "markdown"
        self.save_dir = "reports"
        self.save_formats = "md,html,pdf"
        self.search_timeout = float(os.getenv("SEARCH_TIMEOUT", "6"))
        self.specialist_timeout = float(os.getenv("SPECIALIST_TIMEOUT", "45"))
        self.last_results: Optional[Dict[str, Any]] = None
        self.bilingual_report = False
        self.research_mode = "deep"  # "quick" or "deep"
        self.i18n = I18N(lang)

    def _render_header(self) -> None:
        from rich.panel import Panel
        mode_label = "Quick" if self.research_mode == "quick" else "Deep"
        subtitle = (
            f"provider={self.provider} | model={self.model} | iterations={self.max_iterations} | "
            f"mode={mode_label} | search_timeout={self.search_timeout:.1f}s"
        )
        self.console.print(
            Panel(
                self.i18n.get("title"),
                title="🐝 SwarmSearch",
                subtitle=subtitle,
                border_style="cyan",
            )
        )

    def _render_menu(self) -> None:
        from rich.table import Table
        table = Table(title=self.i18n.get("choice"), show_header=True, header_style="bold magenta")
        table.add_column("Key", style="cyan", width=8)
        table.add_column("Action", style="white")
        table.add_row("1", self.i18n.get("new_research"))
        table.add_row("2", self.i18n.get("settings"))
        table.add_row("3", self.i18n.get("providers"))
        table.add_row("4", self.i18n.get("export"))
        table.add_row("5", self.i18n.get("preview"))
        table.add_row("L", "切换语言 (Switch Language)")
        table.add_row("0", self.i18n.get("exit"))
        self.console.print(table)

    def _settings_menu(self) -> None:
        from rich.prompt import Prompt, IntPrompt, Confirm
        while True:
            self.console.print("")
            self.console.print(f"[bold cyan]{self.i18n.get('settings')}[/bold cyan]")
            self.console.print(f"1) {self.i18n.get('save_dir')}: {self.save_dir}")
            self.console.print(f"2) {self.i18n.get('max_iter')}: {self.max_iterations}")
            self.console.print(f"3) {self.i18n.get('bilingual_report')}: {'ON' if self.bilingual_report else 'OFF'}")
            self.console.print(f"4) {self.i18n.get('verbose')}: {'ON' if self.verbose else 'OFF'}")
            self.console.print(f"5) {self.i18n.get('timeout_search')}: {self.search_timeout}s")
            mode_label = "Quick Search" if self.research_mode == "quick" else "Deep Research"
            self.console.print(f"6) Research mode: {mode_label}")
            self.console.print("0) Back")
            choice = Prompt.ask(self.i18n.get("choice"), default="0")

            if choice == "0": break
            elif choice == "1": self.save_dir = Prompt.ask(self.i18n.get("save_dir"), default=self.save_dir)
            elif choice == "2": self.max_iterations = IntPrompt.ask(self.i18n.get("max_iter"), default=self.max_iterations)
            elif choice == "3": self.bilingual_report = not self.bilingual_report
            elif choice == "4": self.verbose = not self.verbose
            elif choice == "5": self.search_timeout = float(Prompt.ask(self.i18n.get("timeout_search"), default=str(self.search_timeout)))
            elif choice == "6": self.research_mode = "quick" if self.research_mode == "deep" else "deep"

    def _export_last_report(self) -> None:
        from rich.prompt import Confirm
        if not self.last_results or self.last_results.get("status") != "completed":
            self.console.print(f"[yellow]{self.i18n.get('no_report')}[/yellow]")
            return
        if not Confirm.ask(self.i18n.get("export_now"), default=True):
            return
        report = self.last_results.get("report", {})
        formats = [f.strip() for f in self.save_formats.split(",") if f.strip()]
        
        # Determine language variant
        lang_variant = "bilingual" if self.bilingual_report else ("zh" if self.i18n.lang == "zh" else "en")
        
        saved = ReportFormatter.save_report(report, output_dir=self.save_dir, formats=formats, lang=lang_variant)
        if saved:
            self.console.print(f"[green]{self.i18n.get('export_done')}:[/green]")
            for k, p in saved.items():
                self.console.print(f"- {p}")

    def _format_progress_event(self, event: Dict[str, Any]) -> str:
        # Translation of events based on language
        event_name = event.get("event", "unknown")
        timestamp = event.get("timestamp", "")
        time_str = timestamp[11:19] if len(timestamp) >= 19 else "--:--:--"
        
        agent = event.get("agent", "unknown")
        if self.i18n.lang == "zh":
            if event_name == "session_started": return f"[{time_str}] 研究会话开始"
            if event_name == "session_completed": return f"[{time_str}] 研究会话完成"
            if event_name == "agent_started": return f"[{time_str}] 智能体启动: {agent}"
            if event_name == "agent_completed": return f"[{time_str}] 智能体完成: {agent}"
            if event_name == "translating_report": 
                status = "开始" if event.get("status") == "started" else "完成"
                return f"[{time_str}] 正在生成多语言报告: {status}"
        
        return f"[{time_str}] {event_name}: {agent}"

    def _run_new_research(self) -> None:
        from rich.prompt import Prompt
        from rich.live import Live
        
        query = Prompt.ask(self.i18n.get("query_prompt")).strip()
        if not query: return

        progress_queue: queue.Queue = queue.Queue()
        progress_lines: List[str] = []
        holder: Dict[str, Any] = {}

        def progress_callback(event: Dict[str, Any]) -> None:
            progress_queue.put(event)

        def worker():
            try:
                os.environ["SEARCH_TIMEOUT"] = str(self.search_timeout)
                os.environ["SPECIALIST_TIMEOUT"] = str(self.specialist_timeout)
                holder["value"] = asyncio.run(
                    execute_research(
                        query=query, keys=self.keys, provider=self.provider,
                        model_key=self.model, max_iterations=self.max_iterations,
                        verbose=self.verbose, progress_callback=progress_callback,
                        generate_bilingual=self.bilingual_report,
                        research_mode=self.research_mode
                    )
                )
            except Exception as exc: holder["error"] = str(exc)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        start_ts = time.time()

        from rich.panel import Panel
        with Live(Panel(self.i18n.get("waiting"), title=self.i18n.get("process")), console=self.console) as live:
            while thread.is_alive() or not progress_queue.empty():
                try:
                    while True:
                        event = progress_queue.get_nowait()
                        progress_lines.append(self._format_progress_event(event))
                except queue.Empty: pass
                
                body = "\n".join(progress_lines[-15:])
                footer = f"{self.i18n.get('elapsed')}: {time.time() - start_ts:.1f}s"
                live.update(Panel(body + "\n\n" + footer, title=self.i18n.get("process"), border_style="cyan"))
                time.sleep(0.1)

        if "error" in holder:
            self.console.print(f"[red]Error: {holder['error']}[/red]")
            return

        self.last_results = holder.get("value", ({}, []))[0]
        self._print_summary()

    def _print_summary(self) -> None:
        from rich.panel import Panel
        if not self.last_results: return
        report = self.last_results.get("report", {})
        stats = report.get("statistics", {})
        text = (
            f"{self.i18n.get('status')}: {self.i18n.get('completed')}\n"
            f"{self.i18n.get('words')}: {report.get('word_count', 0)}\n"
            f"{self.i18n.get('confidence')}: {stats.get('synthesis_confidence', 0):.2f}"
        )
        self.console.print(Panel(text, title=self.i18n.get("research_summary"), border_style="green"))

    def run(self) -> int:
        from rich.prompt import Prompt
        while True:
            self.console.clear()
            self._render_header()
            self._render_menu()
            choice = Prompt.ask(self.i18n.get("choice"), default="1").upper()

            if choice == "0": return 0
            elif choice == "1": self._run_new_research()
            elif choice == "2": self._settings_menu()
            elif choice == "4": self._export_last_report()
            elif choice == "L":
                new_lang = "zh" if self.i18n.lang == "en" else "en"
                self.i18n.set_lang(new_lang)
                self.console.print(f"[green]{self.i18n.get('lang_set')}[/green]")
            
            input("\nPress Enter...")

def main():
    # Configure logging before anything else
    import logging
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
    )

    bootstrap_env()
    keys = shared_load_keys_json()
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="*", help="Query")
    parser.add_argument("--lang", default="zh", choices=["en", "zh"])
    parser.add_argument("--provider", help="Provider")
    parser.add_argument("--model", help="Model")
    parser.add_argument("--max-iterations", type=int, default=15, help="Max iterations")
    parser.add_argument("--mode", default="deep", choices=["quick", "deep"],
                        help="Research mode: quick (parallel) or deep (full pipeline)")
    parser.add_argument("--list", action="store_true", help="List providers and models")
    args = parser.parse_args()

    if args.list:
        providers = keys.get("providers", {})
        print("Available providers and models:")
        for provider, cfg in providers.items():
            print(f"- {provider}")
            models = cfg.get("models", {})
            for m in models:
                print(f"  - {m}")
        return 0
    
    query_text = " ".join(args.query).strip()
    if not query_text:
        app = SwarmSearchTUI(keys, lang=args.lang)
        return app.run()
    
    # Non-interactive mode
    provider, model = shared_resolve_provider_model(keys, args.provider, args.model)
    print(f"Starting research: {query_text} (Provider: {provider}, Model: {model})", flush=True)
    
    results, warnings = asyncio.run(
        execute_research(
            query=query_text,
            keys=keys,
            provider=provider,
            model_key=model,
            max_iterations=args.max_iterations,
            verbose=True,
            generate_bilingual=True,
            research_mode=args.mode
        )
    )
    
    if results.get("status") == "completed":
        report = results.get("report", {})
        saved = ReportFormatter.save_report(report, lang="bilingual", formats=["md", "html", "pdf"])
        print("\nResearch Completed!", flush=True)
        print(f"Words: {report.get('word_count')}", flush=True)
        print("Files saved:", flush=True)
        for k, p in saved.items():
            print(f"- {p}", flush=True)
    else:
        print(f"Research failed: {results.get('error')}", flush=True)
    
    return 0

if __name__ == "__main__":
    main()
