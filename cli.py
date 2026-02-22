#!/usr/bin/env python3
"""
SwarmSearch CLI/TUI

Supports:
- Classic CLI for scripting
- Interactive TUI (graphical command line) powered by rich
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

from src.swarm_research import SwarmResearch
from src.utils.env_loader import (
    apply_keys_to_env,
    bootstrap_env,
    load_keys_json as shared_load_keys_json,
    resolve_provider_model as shared_resolve_provider_model,
)
from src.utils.report_formatter import ReportFormatter


async def search_similar_research(query: str, top_k: int = 5) -> None:
    """Search similar research in vector store."""
    swarm = SwarmResearch()
    results = await swarm.search_similar_research(query, top_k=top_k)

    if not results:
        print("No similar research found.")
        return

    print(f"\nFound {len(results)} similar studies:\n")
    for i, r in enumerate(results, 1):
        print(f"{i}. {r['report_title']}")
        print(f"   Score: {r['similarity_score']:.2f}")
        print(f"   Date: {r['created_at']}")
        print(f"   Summary: {r['report_summary'][:300]}...\n")


async def list_research_records(limit: int = 20) -> None:
    """List research records in vector store."""
    swarm = SwarmResearch()
    records = await swarm.list_research_records(limit=limit)

    if not records:
        print("No research records found.")
        return

    print(f"\nFound {len(records)} records:\n")
    for i, r in enumerate(records, 1):
        print(f"{i}. {r['report_title']}")
        print(f"   Query: {r['query']}")
        print(f"   Date: {r['created_at']}")
        print(f"   Words: {r['word_count']:,}\n")


async def execute_research_with_vector_store(
    query: str,
    keys: Dict[str, Any],
    provider: str,
    model_key: str,
    max_iterations: int,
    verbose: bool,
    auto_save: bool = False,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Execute research with optional vector store auto-save."""
    warnings = validate_provider_model(keys, provider, model_key)
    set_env_from_keys(keys, provider, model_key)

    swarm = SwarmResearch()

    if auto_save:
        results = await swarm.research_with_vector_store(
            query=query,
            max_iterations=max_iterations,
            verbose=verbose,
            progress_callback=progress_callback,
            auto_save=True,
        )
    else:
        results = await swarm.research(
            query=query,
            max_iterations=max_iterations,
            verbose=verbose,
            progress_callback=progress_callback,
        )
    return results, warnings


def load_keys_json() -> Dict[str, Any]:
    """Load keys.json from common locations."""
    return shared_load_keys_json()


def list_providers(keys: Dict[str, Any]) -> Dict[str, Any]:
    return keys.get("providers", {}) if isinstance(keys, dict) else {}


def resolve_provider_model(
    args_provider: Optional[str],
    args_model: Optional[str],
    keys: Dict[str, Any],
) -> Tuple[str, str]:
    return shared_resolve_provider_model(
        keys=keys,
        preferred_provider=args_provider,
        preferred_model=args_model,
    )


def set_env_from_keys(keys: Dict[str, Any], provider: str, model_key: str) -> None:
    overwrite = os.getenv("LLM_PROVIDER") != provider or os.getenv("LLM_MODEL_KEY") != model_key
    apply_keys_to_env(
        keys=keys,
        provider=provider,
        model_key=model_key,
        overwrite=overwrite,
    )


def validate_provider_model(
    keys: Dict[str, Any],
    provider: str,
    model_key: str,
) -> List[str]:
    warnings: List[str] = []
    providers = list_providers(keys)
    if providers:
        if provider not in providers:
            warnings.append(
                f"provider '{provider}' not found in keys.json; using environment/defaults."
            )
        else:
            models = providers.get(provider, {}).get("models", {})
            if models and model_key not in models:
                warnings.append(
                    f"model '{model_key}' not found under provider '{provider}' in keys.json."
                )
    return warnings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swarmsearch",
        description="SwarmSearch deep research CLI/TUI",
    )
    parser.add_argument("query", nargs="*", help="Research query text.")
    parser.add_argument("--provider", help="LLM provider key from keys.json (e.g., alibaba).")
    parser.add_argument("--model", help="Model key from keys.json (e.g., qwen-flash).")
    parser.add_argument("--max-iterations", type=int, default=15, help="Max agent handoffs.")
    parser.add_argument("--verbose", action="store_true", help="Show verbose progress.")
    parser.add_argument("--output", choices=["markdown", "html", "json", "none"], default="markdown")
    parser.add_argument("--save-dir", default="", help="Save report files to this directory.")
    parser.add_argument("--save-formats", default="md,html", help="Comma-separated: md,html,pdf.")
    parser.add_argument("--list", action="store_true", help="List available providers and models.")
    parser.add_argument("--tui", action="store_true", help="Start interactive graphical command line mode.")
    # Vector store options
    parser.add_argument("--search-similar", metavar="QUERY", help="Search similar research in vector store.")
    parser.add_argument("--list-research", action="store_true", help="List research records in vector store.")
    parser.add_argument("--auto-save", action="store_true", help="Automatically save research to vector store.")
    return parser


def print_list(keys: Dict[str, Any]) -> None:
    providers = list_providers(keys)
    if not providers:
        print("No providers found in keys.json.", file=sys.stderr)
        return
    print("Available providers and models:")
    for provider, cfg in providers.items():
        print(f"- {provider}")
        models = cfg.get("models", {})
        if models:
            for model_key in models.keys():
                print(f"  - {model_key}")
        else:
            print("  - (no models defined)")


async def execute_research(
    query: str,
    keys: Dict[str, Any],
    provider: str,
    model_key: str,
    max_iterations: int,
    verbose: bool,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    warnings = validate_provider_model(keys, provider, model_key)
    set_env_from_keys(keys, provider, model_key)

    swarm = SwarmResearch()
    results = await swarm.research(
        query=query,
        max_iterations=max_iterations,
        verbose=verbose,
        progress_callback=progress_callback,
    )
    return results, warnings


async def run_research(args) -> int:
    bootstrap_env(provider=args.provider, model_key=args.model)
    keys = load_keys_json()

    if args.list:
        print_list(keys)
        return 0

    # Vector store commands
    if args.search_similar:
        await search_similar_research(args.search_similar)
        return 0

    if args.list_research:
        await list_research_records()
        return 0

    query = " ".join(args.query).strip()
    if not query:
        print("Query is required. Example: swarmsearch \"Your question here\"", file=sys.stderr)
        return 2

    provider, model_key = resolve_provider_model(args.provider, args.model, keys)

    if args.auto_save:
        results, warnings = await execute_research_with_vector_store(
            query=query,
            keys=keys,
            provider=provider,
            model_key=model_key,
            max_iterations=args.max_iterations,
            verbose=args.verbose,
            auto_save=True,
        )
    else:
        results, warnings = await execute_research(
            query=query,
            keys=keys,
            provider=provider,
            model_key=model_key,
            max_iterations=args.max_iterations,
            verbose=args.verbose,
        )

    for msg in warnings:
        print(f"Warning: {msg}", file=sys.stderr)

    if results.get("status") != "completed":
        print(f"Research failed: {results.get('error', 'Unknown error')}", file=sys.stderr)
        return 1

    report = results.get("report", {})

    if args.save_dir:
        formats = [f.strip() for f in args.save_formats.split(",") if f.strip()]
        saved = ReportFormatter.save_report(report, output_dir=args.save_dir, formats=formats)
        if saved:
            print("Saved reports:")
            for fmt, path in saved.items():
                print(f"- {fmt}: {path}")

    # 设置 UTF-8 编码以支持 Windows 终端
    import sys
    if sys.platform == "win32":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

    if args.output == "markdown":
        print(report.get("markdown", ""))
    elif args.output == "html":
        print(ReportFormatter.to_html(report))
    elif args.output == "json":
        print(json.dumps(results, ensure_ascii=False, indent=2))

    return 0


class SwarmSearchTUI:
    """Interactive graphical command line experience using rich."""

    def __init__(self, keys: Dict[str, Any]):
        from rich.console import Console

        self.console = Console()
        self.keys = keys
        self.providers = list_providers(keys)
        self.provider, self.model = resolve_provider_model(None, None, keys)
        self.max_iterations = 15
        self.verbose = False
        self.output = "markdown"
        self.save_dir = "reports"
        self.save_formats = "md,html"
        self.search_timeout = float(os.getenv("SEARCH_TIMEOUT", "6"))
        self.specialist_timeout = float(os.getenv("SPECIALIST_TIMEOUT", "45"))
        self.last_results: Optional[Dict[str, Any]] = None

    def _render_header(self) -> None:
        from rich.panel import Panel

        subtitle = (
            f"provider={self.provider} | model={self.model} | max_iterations={self.max_iterations} | "
            f"search_timeout={self.search_timeout:.1f}s | specialist_timeout={self.specialist_timeout:.1f}s"
        )
        self.console.print(
            Panel(
                "SwarmSearch Interactive TUI",
                title="Deep Search",
                subtitle=subtitle,
                border_style="cyan",
            )
        )

    def _render_menu(self) -> None:
        from rich.table import Table

        table = Table(title="Actions", show_header=True, header_style="bold magenta")
        table.add_column("Key", style="cyan", width=8)
        table.add_column("Action", style="white")
        table.add_row("1", "New research")
        table.add_row("2", "Settings")
        table.add_row("3", "Providers/models")
        table.add_row("4", "Export last report")
        table.add_row("5", "Preview last report")
        table.add_row("0", "Exit")
        self.console.print(table)

    def _list_providers_rich(self) -> None:
        from rich.table import Table

        if not self.providers:
            self.console.print("[yellow]No providers found in keys.json[/yellow]")
            return

        table = Table(title="Providers in keys.json", header_style="bold green")
        table.add_column("Provider", style="cyan")
        table.add_column("Model keys", style="white")
        for provider, cfg in self.providers.items():
            models = cfg.get("models", {})
            model_text = ", ".join(models.keys()) if models else "(none)"
            table.add_row(provider, model_text)
        self.console.print(table)

    def _set_provider(self) -> None:
        from rich.prompt import Prompt
        from rich.table import Table

        if not self.providers:
            self.console.print("[yellow]No providers available in keys.json.[/yellow]")
            return

        names = list(self.providers.keys())
        table = Table(title="Select Provider", header_style="bold blue")
        table.add_column("Index", style="cyan")
        table.add_column("Provider", style="white")
        for i, name in enumerate(names, start=1):
            table.add_row(str(i), name)
        self.console.print(table)

        selected = Prompt.ask("Provider index", default="1")
        if not selected.isdigit():
            self.console.print("[red]Invalid input[/red]")
            return
        idx = int(selected) - 1
        if idx < 0 or idx >= len(names):
            self.console.print("[red]Out of range[/red]")
            return

        self.provider = names[idx]
        models = self.providers.get(self.provider, {}).get("models", {})
        if models:
            self.model = next(iter(models.keys()))
        self.console.print(f"[green]Provider set to {self.provider}[/green]")

    def _set_model(self) -> None:
        from rich.prompt import Prompt
        from rich.table import Table

        models = self.providers.get(self.provider, {}).get("models", {})
        if not models:
            self.console.print(f"[yellow]No models defined for provider {self.provider}[/yellow]")
            return

        model_keys = list(models.keys())
        table = Table(title=f"Select Model ({self.provider})", header_style="bold blue")
        table.add_column("Index", style="cyan")
        table.add_column("Model key", style="white")
        table.add_column("Model name", style="green")
        for i, key in enumerate(model_keys, start=1):
            table.add_row(str(i), key, str(models.get(key)))
        self.console.print(table)

        selected = Prompt.ask("Model index", default="1")
        if not selected.isdigit():
            self.console.print("[red]Invalid input[/red]")
            return
        idx = int(selected) - 1
        if idx < 0 or idx >= len(model_keys):
            self.console.print("[red]Out of range[/red]")
            return

        self.model = model_keys[idx]
        self.console.print(f"[green]Model set to {self.model}[/green]")

    def _settings_menu(self) -> None:
        from rich.prompt import Prompt, IntPrompt

        while True:
            self.console.print("")
            self.console.print("[bold cyan]Settings[/bold cyan]")
            self.console.print("1) Set provider")
            self.console.print("2) Set model")
            self.console.print("3) Set max iterations")
            self.console.print("4) Toggle verbose")
            self.console.print("5) Set default output")
            self.console.print("6) Set save directory")
            self.console.print("7) Set save formats")
            self.console.print(f"8) Set search timeout ({self.search_timeout:.1f}s)")
            self.console.print(f"9) Set specialist timeout ({self.specialist_timeout:.1f}s)")
            self.console.print("0) Back")
            choice = Prompt.ask("Choice", default="0")

            if choice == "0":
                return
            if choice == "1":
                self._set_provider()
            elif choice == "2":
                self._set_model()
            elif choice == "3":
                val = IntPrompt.ask("Max iterations", default=self.max_iterations)
                if val < 1:
                    self.console.print("[red]Must be >= 1[/red]")
                else:
                    self.max_iterations = val
            elif choice == "4":
                self.verbose = not self.verbose
                self.console.print(f"[green]Verbose={self.verbose}[/green]")
            elif choice == "5":
                out = Prompt.ask("Output mode", choices=["markdown", "html", "json", "none"], default=self.output)
                self.output = out
            elif choice == "6":
                self.save_dir = Prompt.ask("Save directory", default=self.save_dir)
            elif choice == "7":
                self.save_formats = Prompt.ask("Save formats", default=self.save_formats)
            elif choice == "8":
                val = Prompt.ask("Search timeout seconds", default=f"{self.search_timeout:.1f}")
                try:
                    timeout_val = float(val)
                    if timeout_val <= 0:
                        self.console.print("[red]Must be > 0[/red]")
                    else:
                        self.search_timeout = timeout_val
                        self.console.print(f"[green]Search timeout={self.search_timeout:.1f}s[/green]")
                except ValueError:
                    self.console.print("[red]Invalid number[/red]")
            elif choice == "9":
                val = Prompt.ask("Specialist timeout seconds", default=f"{self.specialist_timeout:.1f}")
                try:
                    timeout_val = float(val)
                    if timeout_val <= 0:
                        self.console.print("[red]Must be > 0[/red]")
                    else:
                        self.specialist_timeout = timeout_val
                        self.console.print(f"[green]Specialist timeout={self.specialist_timeout:.1f}s[/green]")
                except ValueError:
                    self.console.print("[red]Invalid number[/red]")
            else:
                self.console.print("[red]Invalid choice[/red]")

    def _print_result_summary(self, results: Dict[str, Any], warnings: List[str]) -> None:
        from rich.panel import Panel

        if warnings:
            for msg in warnings:
                self.console.print(f"[yellow]Warning: {msg}[/yellow]")

        if results.get("status") != "completed":
            self.console.print(f"[red]Research failed: {results.get('error', 'Unknown error')}[/red]")
            return

        report = results.get("report", {})
        stats = report.get("statistics", {})
        text = (
            f"Status: completed\n"
            f"Iterations: {results.get('iterations', 0)}\n"
            f"Words: {report.get('word_count', 0)}\n"
            f"Sections: {stats.get('sections_count', 0)}\n"
            f"Confidence: {stats.get('synthesis_confidence', 0):.2f}"
        )
        self.console.print(Panel(text, title="Research Summary", border_style="green"))

    def _print_report_preview(self, results: Dict[str, Any]) -> None:
        from rich.panel import Panel

        if results.get("status") != "completed":
            self.console.print("[yellow]No successful report available.[/yellow]")
            return
        markdown = results.get("report", {}).get("markdown", "")
        if not markdown.strip():
            self.console.print("[yellow]Report is empty.[/yellow]")
            return
        preview = markdown[:2000]
        if len(markdown) > 2000:
            preview += "\n\n... (truncated)"
        self.console.print(Panel(preview, title="Report Preview", border_style="blue"))

    def _export_last_report(self) -> None:
        from rich.prompt import Confirm

        if not self.last_results or self.last_results.get("status") != "completed":
            self.console.print("[yellow]No report available to export.[/yellow]")
            return

        if not Confirm.ask("Export now?", default=True):
            return

        report = self.last_results.get("report", {})
        formats = [f.strip() for f in self.save_formats.split(",") if f.strip()]
        saved = ReportFormatter.save_report(report, output_dir=self.save_dir, formats=formats)
        if saved:
            self.console.print("[green]Export completed:[/green]")
            for fmt, path in saved.items():
                self.console.print(f"- {fmt}: {path}")
        else:
            self.console.print("[yellow]No files were exported.[/yellow]")

    def _render_output(self, results: Dict[str, Any]) -> None:
        if results.get("status") != "completed":
            return
        report = results.get("report", {})
        if self.output == "markdown":
            self._print_report_preview(results)
        elif self.output == "html":
            html = ReportFormatter.to_html(report)
            self.console.print(html[:1200] + ("\n... (truncated)" if len(html) > 1200 else ""))
        elif self.output == "json":
            self.console.print_json(data=results)

    def _format_progress_event(self, event: Dict[str, Any]) -> str:
        event_name = event.get("event", "unknown")
        timestamp = event.get("timestamp", "")
        time_str = timestamp[11:19] if len(timestamp) >= 19 else "--:--:--"

        if event_name == "session_started":
            return f"[{time_str}] Session started"
        if event_name == "session_completed":
            return f"[{time_str}] Session completed"
        if event_name == "session_failed":
            return f"[{time_str}] Session failed: {event.get('error', 'unknown')}"
        if event_name == "agent_started":
            return f"[{time_str}] Agent started: {event.get('agent', 'unknown')}"
        if event_name == "agent_completed":
            return f"[{time_str}] Agent done: {event.get('agent', 'unknown')}"
        if event_name == "task_started":
            return f"[{time_str}] Start task: {event.get('task_name')} -> {event.get('target_agent')}"
        if event_name == "task_completed":
            return f"[{time_str}] Done task: {event.get('task_name')}"
        if event_name == "task_failed":
            return f"[{time_str}] Task failed: {event.get('task_name')} ({event.get('error', 'unknown')})"
        if event_name == "specialist_started":
            return f"[{time_str}] Running: {event.get('specialist')}"
        if event_name == "specialist_completed":
            return f"[{time_str}] Finished: {event.get('specialist')}"
        if event_name == "specialist_timeout":
            return f"[{time_str}] Timeout: {event.get('specialist')}"
        if event_name == "specialist_failed":
            return f"[{time_str}] Failed: {event.get('specialist')} ({event.get('error', 'unknown')})"
        if event_name == "search_subquery_started":
            return (
                f"[{time_str}] Search {event.get('index', '?')}/{event.get('total', '?')} start: "
                f"{event.get('query', '')}"
            )
        if event_name == "search_subquery_completed":
            return (
                f"[{time_str}] Search {event.get('index', '?')}/{event.get('total', '?')} done: "
                f"results={event.get('result_count', 0)}"
            )
        if event_name == "search_subquery_failed":
            return (
                f"[{time_str}] Search {event.get('index', '?')}/{event.get('total', '?')} failed: "
                f"{event.get('error', 'unknown')}"
            )
        if event_name == "search_progress":
            return (
                f"[{time_str}] Search progress: completed={event.get('completed', 0)}/"
                f"{event.get('total', 0)}, pending={event.get('pending', 0)}"
            )
        if event_name == "search_executor_timeout":
            return (
                f"[{time_str}] Search executor timeout after {event.get('timeout_seconds', 0):.1f}s "
                f"(pending={event.get('pending', 0)})"
            )
        if event_name == "deep_research_started":
            return f"[{time_str}] DeepResearch started, gaps={event.get('gaps_count', 0)}"
        if event_name == "deep_research_skipped":
            return f"[{time_str}] DeepResearch skipped (no gaps)"
        if event_name == "deep_research_gap_started":
            return f"[{time_str}] Deep gap #{event.get('gap_index', '?')} start: {event.get('gap_topic', 'unknown')}"
        if event_name == "deep_research_gap_completed":
            return (
                f"[{time_str}] Deep gap #{event.get('gap_index', '?')} done: "
                f"{event.get('gap_topic', 'unknown')} (conf={event.get('confidence', 0):.2f})"
            )
        if event_name == "deep_research_completed":
            return f"[{time_str}] DeepResearch completed, gaps={event.get('gaps_researched', 0)}"
        if event_name == "deep_research_failed":
            return f"[{time_str}] DeepResearch failed: {event.get('error', 'unknown')}"

        return f"[{time_str}] {event_name}"

    def _build_progress_panel(self, lines: List[str], running: bool, elapsed_seconds: float, last_event: str):
        from rich.panel import Panel

        if not lines:
            lines = ["Waiting for events..."]
        footer = f"Elapsed: {elapsed_seconds:.1f}s | Last: {last_event}"
        body = "\n".join(lines[-16:] + [footer])
        title = "DeepResearch Process (Running)" if running else "DeepResearch Process (Completed)"
        return Panel(body, title=title, border_style="cyan")

    def _run_new_research(self) -> None:
        from rich.prompt import Prompt
        from rich.live import Live

        query = Prompt.ask("Research query").strip()
        if not query:
            self.console.print("[yellow]Query is empty.[/yellow]")
            return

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
                        query=query,
                        keys=self.keys,
                        provider=self.provider,
                        model_key=self.model,
                        max_iterations=self.max_iterations,
                        verbose=self.verbose,
                        progress_callback=progress_callback,
                    )
                )
            except Exception as exc:
                holder["error"] = str(exc)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        start_ts = time.time()
        last_event = "waiting"

        with Live(
            self._build_progress_panel(progress_lines, running=True, elapsed_seconds=0.0, last_event=last_event),
            console=self.console,
            refresh_per_second=10,
        ) as live:
            while thread.is_alive() or not progress_queue.empty():
                while True:
                    try:
                        event = progress_queue.get_nowait()
                    except queue.Empty:
                        break
                    line = self._format_progress_event(event)
                    progress_lines.append(line)
                    last_event = event.get("event", "unknown")

                live.update(
                    self._build_progress_panel(
                        progress_lines,
                        running=thread.is_alive(),
                        elapsed_seconds=time.time() - start_ts,
                        last_event=last_event,
                    )
                )
                time.sleep(0.08)

            # Drain any remaining events
            while True:
                try:
                    event = progress_queue.get_nowait()
                except queue.Empty:
                    break
                line = self._format_progress_event(event)
                progress_lines.append(line)
                last_event = event.get("event", "unknown")

            live.update(
                self._build_progress_panel(
                    progress_lines,
                    running=False,
                    elapsed_seconds=time.time() - start_ts,
                    last_event=last_event,
                )
            )

        if "error" in holder:
            self.console.print(f"[red]Research failed: {holder['error']}[/red]")
            return

        results, warnings = holder.get("value", ({}, []))

        self.last_results = results
        self._print_result_summary(results, warnings)
        self._render_output(results)

    def run(self) -> int:
        from rich.prompt import Prompt

        while True:
            self.console.clear()
            self._render_header()
            self._render_menu()
            choice = Prompt.ask("Select action", default="1")

            if choice == "0":
                return 0
            if choice == "1":
                self._run_new_research()
            elif choice == "2":
                self._settings_menu()
            elif choice == "3":
                self._list_providers_rich()
            elif choice == "4":
                self._export_last_report()
            elif choice == "5":
                if self.last_results:
                    self._print_report_preview(self.last_results)
                else:
                    self.console.print("[yellow]No report available.[/yellow]")
            else:
                self.console.print("[red]Invalid choice[/red]")

            input("\nPress Enter to continue...")


def run_tui(keys: Dict[str, Any]) -> int:
    try:
        import rich  # noqa: F401
    except ImportError:
        print(
            "rich is required for TUI mode. Install dependencies with: pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 2

    app = SwarmSearchTUI(keys)
    return app.run()


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    bootstrap_env(provider=args.provider, model_key=args.model)
    keys = load_keys_json()

    query_text = " ".join(args.query).strip()
    if args.tui or (not query_text and not args.list):
        return run_tui(keys)

    return asyncio.run(run_research(args))


if __name__ == "__main__":
    raise SystemExit(main())
