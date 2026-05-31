"""Search result data class with snippet extraction."""

from __future__ import annotations

import re


class SearchResult:
    """A single search hit with highlighted snippet."""

    __slots__ = ("doc_id", "title", "content", "section", "rank", "query", "_cached_snippet")

    def __init__(
        self,
        doc_id: int,
        title: str,
        content: str,
        section: str,
        rank: float,
        query: str,
    ):
        self.doc_id = doc_id
        self.title = title
        self.content = content
        self.section = section
        self.rank = rank
        self.query = query
        self._cached_snippet: str | None = None

    def snippet(self, context_chars: int = 120) -> str:
        """Extract a relevant snippet around the query match."""
        if self._cached_snippet:
            return self._cached_snippet

        # Split query into individual terms
        terms = re.findall(r'[\w\u4e00-\u9fff]+', self.query.lower())

        if not terms:
            return self.content[:context_chars * 2]

        content_lower = self.content.lower()

        # Find first occurrence of any term
        best_pos = len(self.content)
        for t in terms:
            pos = content_lower.find(t)
            if pos != -1 and pos < best_pos:
                best_pos = pos

        if best_pos == len(self.content):
            # No match in content (shouldn't happen with FTS5, but be safe)
            snippet = self.content[:context_chars * 2]
            if len(self.content) > context_chars * 2:
                snippet += "…"
            self._cached_snippet = snippet
            return snippet

        start = max(0, best_pos - context_chars // 2)
        end = min(len(self.content), start + context_chars)

        snippet = ""
        if start > 0:
            snippet += "…"
        snippet += self.content[start:end]
        if end < len(self.content):
            snippet += "…"

        self._cached_snippet = snippet
        return snippet

    def highlight_snippet(self) -> str:
        """Return snippet with ANSI highlighting on query terms."""
        s = self.snippet()
        terms = sorted(
            re.findall(r'[\w\u4e00-\u9fff]+', self.query.lower()),
            key=len, reverse=True,
        )
        for t in terms:
            if not t:
                continue
            s = re.sub(
                re.compile(re.escape(t), re.IGNORECASE),
                lambda m: f"\033[1;31m{m.group(0)}\033[0m",
                s,
            )
        return s

    def __repr__(self) -> str:
        return (
            f"SearchResult(title={self.title!r}, "
            f"section={self.section!r}, rank={self.rank:.2f})"
        )
