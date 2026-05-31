"""
Terminal display formatter for regulation search results.
"""

from __future__ import annotations

import shutil

from .search import SearchResult

# ANSI color codes
class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"


def terminal_width() -> int:
    return max(shutil.get_terminal_size((80, 24)).columns, 60)


def _hr(title: str = "", char: str = "━") -> str:
    w = terminal_width()
    if title:
        side = (w - len(title) - 2) // 2
        return f"{char * side} {title} {char * side}"
    return char * w


def display_results(
    results: list[SearchResult],
    query: str,
    total: int,
    elapsed: float,
) -> str:
    """Format search results as colorful terminal output."""
    if not results:
        return (
            f"\n{Style.DIM}No results for{Style.RESET} "
            f"'{Style.YELLOW}{query}{Style.RESET}'\n"
        )

    lines: list[str] = []
    lines.append("")
    lines.append(
        f"{Style.BOLD}{Style.CYAN}"
        f"{_hr(f'  {query}  ')}"
        f"{Style.RESET}"
    )
    lines.append(
        f"{Style.DIM}{total} result(s) in {elapsed:.2f}s{Style.RESET}"
    )
    lines.append("")

    for i, r in enumerate(results[:20]):
        # Document title badge
        lines.append(
            f"  {Style.BOLD}{r.title}{Style.RESET}"
            f"  {Style.DIM}({r.section}){Style.RESET}"
        )

        # Snippet with highlighting
        snippet = r.highlight_snippet()
        lines.append(f"    {Style.WHITE}{snippet}{Style.RESET}")

        # Separator between results
        if i < len(results) - 1:
            lines.append(f"  {Style.DIM}│{Style.RESET}")

    if total > 20:
        lines.append(
            f"\n  {Style.DIM}… and {total - 20} more results{Style.RESET}"
        )

    lines.append(
        f"\n{Style.CYAN}{Style.DIM}{_hr()}{Style.RESET}"
    )
    return "\n".join(lines)


def display_docs(docs: list[dict]) -> str:
    """Format document list."""
    if not docs:
        return f"\n{Style.DIM}No documents loaded.{Style.RESET}\n"

    lines: list[str] = []
    lines.append("")
    lines.append(
        f"{Style.BOLD}{Style.CYAN}"
        f"{_hr('DOCUMENTS')}"
        f"{Style.RESET}"
    )

    for d in docs:
        lines.append(
            f"  {Style.YELLOW}{d['slug']}{Style.RESET}"
            f"  {Style.BOLD}{d['title']}{Style.RESET}"
            f"  {Style.DIM}({d.get('source','')}){Style.RESET}"
        )

    lines.append(f"\n{Style.DIM}Total: {len(docs)} document(s){Style.RESET}")
    lines.append(
        f"{Style.CYAN}{Style.DIM}{_hr()}{Style.RESET}"
    )
    return "\n".join(lines)


def display_stats(stats: dict) -> str:
    """Format index statistics."""
    return (
        f"\n"
        f"  {Style.BOLD}Documents:{Style.RESET}  {stats['documents']}\n"
        f"  {Style.BOLD}Chunks:{Style.RESET}     {stats['chunks']}\n"
        f"  {Style.BOLD}Total chars:{Style.RESET} {stats['total_chars']:,}\n"
        f"  {Style.BOLD}DB path:{Style.RESET}    {stats['db_path']}\n"
    )
