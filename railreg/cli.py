#!/usr/bin/env python3
"""
railreg CLI — 铁路规章全文检索.

Usage:
    railreg search 信号    # 搜索规章内容
    railreg list           # 列出已加载文档
    railreg add doc.txt    # 添加自定义文档
    railreg remove slug    # 删除文档
    railreg stats          # 索引统计
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from . import __version__
from .index import RegIndex
from .display import (
    display_results,
    display_docs,
    display_stats,
    Style,
)


def build_parser():
    import argparse

    p = argparse.ArgumentParser(
        prog="railreg",
        description="铁路规章全文检索 — Regulation search engine for railway workers",
        epilog="示例:\n"
        "  railreg search 信号机显示距离\n"
        "  railreg search \"闭塞方式 AND 自动\"\n"
        "  railreg list\n"
        "  railreg add 站细.txt\n"
        "  railreg stats\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--version", action="version", version=f"railreg {__version__}",
    )

    sub = p.add_subparsers(dest="command", required=True)

    # ── search ──────────────────────────────────────────────────
    search_p = sub.add_parser(
        "search", aliases=["s", "查"],
        help="全文检索 / Full-text search",
    )
    search_p.add_argument("query", help="搜索关键词 (支持 FTS5 语法: AND OR NOT \"短语\")")
    search_p.add_argument("--limit", "-l", type=int, default=20, help="最大结果数")
    search_p.add_argument("--offset", "-o", type=int, default=0, help="偏移")

    # ── list ────────────────────────────────────────────────────
    sub.add_parser("list", aliases=["ls"], help="列出已加载文档")

    # ── add ─────────────────────────────────────────────────────
    add_p = sub.add_parser(
        "add", aliases=["a", "导入"],
        help="添加文档 (txt/md/pdf)",
    )
    add_p.add_argument("path", help="文件路径")
    add_p.add_argument("--slug", "-s", help="自定义标识符 (默认: 文件名)")
    add_p.add_argument("--title", "-t", help="文档标题 (默认: 文件名)")

    # ── add-text ────────────────────────────────────────────────
    addt_p = sub.add_parser(
        "add-text", aliases=["at"],
        help="直接输入文本添加",
    )
    addt_p.add_argument("slug", help="文档标识符")
    addt_p.add_argument("--title", "-t", required=True, help="文档标题")
    addt_p.add_argument("--source", help="来源")
    addt_p.add_argument("--author", "-a", help="发布机构")
    addt_p.add_argument("--year", "-y", help="年份")

    # ── remove ──────────────────────────────────────────────────
    rm_p = sub.add_parser(
        "remove", aliases=["rm", "删除"],
        help="删除文档",
    )
    rm_p.add_argument("slug", help="文档标识符")

    # ── stats ───────────────────────────────────────────────────
    sub.add_parser("stats", aliases=["st", "统计"], help="索引统计")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        index = RegIndex()

        if args.command in ("search", "s", "查"):
            return _cmd_search(index, args)
        elif args.command in ("list", "ls"):
            return _cmd_list(index)
        elif args.command in ("add", "a", "导入"):
            return _cmd_add(index, args)
        elif args.command in ("add-text", "at"):
            return _cmd_add_text(index, args)
        elif args.command in ("remove", "rm", "删除"):
            return _cmd_remove(index, args)
        elif args.command in ("stats", "st", "统计"):
            return _cmd_stats(index)
        else:
            parser.print_help()
            return 1

    except KeyboardInterrupt:
        print()
        return 1
    except Exception as exc:
        print(f"\n{Style.RED}Error: {exc}{Style.RESET}", file=sys.stderr)
        return 1


def _cmd_search(index: RegIndex, args) -> int:
    t0 = time.time()
    results = index.search(args.query, limit=args.limit, offset=args.offset)
    total = index.count(args.query)
    elapsed = time.time() - t0
    print(display_results(results, args.query, total, elapsed))
    return 0


def _cmd_list(index: RegIndex) -> int:
    docs = index.list_docs()
    print(display_docs(docs))
    return 0


def _cmd_add(index: RegIndex, args) -> int:
    path = Path(args.path)
    if not path.exists():
        print(f"{Style.RED}File not found: {path}{Style.RESET}", file=sys.stderr)
        return 1

    # Read text from file
    if path.suffix.lower() in (".txt", ".md"):
        text = path.read_text("utf-8", errors="replace")
    elif path.suffix.lower() == ".pdf":
        try:
            import pypdf
        except ImportError:
            print(
                f"{Style.YELLOW}PDF support requires: pip install pypdf{Style.RESET}",
                file=sys.stderr,
            )
            return 1
        reader = pypdf.PdfReader(path)
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
    else:
        print(f"{Style.RED}Unsupported format: {path.suffix}{Style.RESET}",
              file=sys.stderr)
        return 1

    slug = args.slug or path.stem
    title = args.title or path.stem
    result = index.add_text(slug, title, text, source=str(path))
    print(
        f"\n  {Style.GREEN}✓{Style.RESET} Imported "
        f"'{Style.BOLD}{title}{Style.RESET}' "
        f"({result['chunks']} chunks)"
    )
    return 0


def _cmd_add_text(index: RegIndex, args) -> int:
    # Read text from stdin
    print(f"{Style.DIM}Paste text below, then Ctrl+D to finish:{Style.RESET}",
          file=sys.stderr)
    lines = sys.stdin.read()
    if not lines.strip():
        print(f"{Style.RED}No input.{Style.RESET}", file=sys.stderr)
        return 1
    result = index.add_text(
        args.slug,
        args.title or args.slug,
        lines,
        source=args.source or "stdin",
        author=args.author or "",
        year=args.year or "",
    )
    print(
        f"\n  {Style.GREEN}✓{Style.RESET} Added "
        f"'{Style.BOLD}{result['slug']}{Style.RESET}' "
        f"({result['chunks']} chunks)"
    )
    return 0


def _cmd_remove(index: RegIndex, args) -> int:
    if index.remove(args.slug):
        print(f"\n  Removed '{args.slug}'")
    else:
        print(f"{Style.RED}Not found: {args.slug}{Style.RESET}", file=sys.stderr)
        return 1
    return 0


def _cmd_stats(index: RegIndex) -> int:
    s = index.stats()
    print(display_stats(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
