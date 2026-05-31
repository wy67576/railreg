"""
SQLite FTS5 full-text index for railway regulations.

Handles document import, chunking, and search indexing.
Supports plain text, Markdown, and PDF text extraction (via pypdf if installed).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from .search import SearchResult

DB_DIR = Path.home() / ".cache" / "railreg"
DB_PATH = DB_DIR / "index.db"


def _get_db() -> sqlite3.Connection:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


class RegIndex:
    """Railway regulation full-text index backed by SQLite FTS5."""

    def __init__(self):
        self._conn = _get_db()
        self._ensure_schema()

    def _ensure_schema(self):
        c = self._conn
        c.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                slug        TEXT UNIQUE NOT NULL,
                title       TEXT NOT NULL,
                source      TEXT DEFAULT '',
                author      TEXT DEFAULT '',
                year        TEXT DEFAULT '',
                added_at    TEXT DEFAULT (datetime('now')),
                updated_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks
            USING fts5(
                doc_id,
                title,
                content,
                section
            );

            CREATE TABLE IF NOT EXISTS meta (
                key   TEXT PRIMARY KEY,
                value TEXT
            );
        """)
        self._conn.commit()

    # ── Document management ────────────────────────────────────────

    def list_docs(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT id, slug, title, source, author, year, added_at "
            "FROM documents ORDER BY added_at DESC"
        ).fetchall()
        return [
            {
                "id": r[0], "slug": r[1], "title": r[2],
                "source": r[3], "author": r[4], "year": r[5],
                "added_at": r[6],
            }
            for r in rows
        ]

    def get_doc(self, slug: str) -> dict[str, Any] | None:
        r = self._conn.execute(
            "SELECT id, slug, title, source, author, year, added_at "
            "FROM documents WHERE slug = ?", (slug,)
        ).fetchone()
        if not r:
            return None
        return {
            "id": r[0], "slug": r[1], "title": r[2],
            "source": r[3], "author": r[4], "year": r[5],
            "added_at": r[6],
        }

    def add_text(
        self,
        slug: str,
        title: str,
        text: str,
        source: str = "",
        author: str = "",
        year: str = "",
        chunk_size: int = 800,
        chunk_overlap: int = 100,
    ) -> dict[str, Any]:
        """Add a plain text document to the index.

        Args:
            slug: Unique identifier (e.g. 'tg-2024')
            title: Human-readable title
            text: Full document text
            source: Source URL or origin
            author: Issuing authority
            year: Publication year
            chunk_size: Characters per chunk
            chunk_overlap: Overlap between chunks
        """
        # Upsert document
        self._conn.execute(
            """INSERT INTO documents (slug, title, source, author, year)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(slug) DO UPDATE SET
                   title=excluded.title, source=excluded.source,
                   author=excluded.author, year=excluded.year,
                   updated_at=datetime('now')""",
            (slug, title, source, author, year),
        )
        doc_id = self._conn.execute(
            "SELECT id FROM documents WHERE slug = ?", (slug,)
        ).fetchone()[0]

        # Delete old chunks for this doc
        self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))

        # Chunk and insert
        sections = self._split_sections(text)
        chunks = []
        for sec_title, sec_content in sections:
            sec_chunks = self._chunk_text(sec_content, chunk_size, chunk_overlap)
            for i, ch in enumerate(sec_chunks):
                section_label = f"{sec_title} §{i+1}" if sec_title else f"§{i+1}"
                # Store spaced version for FTS5 tokenization
                spaced = self._space_cjk(ch)
                chunks.append((doc_id, title, spaced, section_label))

        self._conn.executemany(
            "INSERT INTO chunks (doc_id, title, content, section) VALUES (?, ?, ?, ?)",
            chunks,
        )
        self._conn.commit()

        return {"doc_id": doc_id, "slug": slug, "chunks": len(chunks)}

    def add_file(self, path: str, slug: str | None = None) -> dict[str, Any]:
        """Add a file (txt/md/pdf) to the index."""
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"File not found: {p}")

        ext = p.suffix.lower()
        title = p.stem
        source = str(p)

        if ext in (".txt", ".md"):
            text = p.read_text("utf-8", errors="replace")
        elif ext == ".pdf":
            text = self._extract_pdf(p)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        slug = slug or p.stem
        return self.add_text(slug, title, text, source=source)

    def remove(self, slug: str) -> bool:
        doc = self.get_doc(slug)
        if not doc:
            return False
        self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc["id"],))
        self._conn.execute("DELETE FROM documents WHERE id = ?", (doc["id"],))
        self._conn.commit()
        return True

    def stats(self) -> dict[str, Any]:
        doc_count = self._conn.execute(
            "SELECT COUNT(*) FROM documents"
        ).fetchone()[0]
        chunk_count = self._conn.execute(
            "SELECT COUNT(*) FROM chunks"
        ).fetchone()[0]
        total_chars = self._conn.execute(
            "SELECT COALESCE(SUM(LENGTH(content)), 0) FROM chunks"
        ).fetchone()[0]
        return {
            "documents": doc_count,
            "chunks": chunk_count,
            "total_chars": total_chars,
            "db_path": str(DB_PATH),
        }

    # ── Search ⭐ ─────────────────────────────────────────────────

    @staticmethod
    def _space_cjk(text: str) -> str:
        """Insert spaces between CJK characters for FTS5 tokenization."""
        return re.sub(r'([\u4e00-\u9fff])', r' \1', text).strip()

    @staticmethod
    def _unspace_cjk(text: str) -> str:
        """Remove spaces between CJK characters (restore natural form)."""
        return re.sub(r'(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])', '', text)

    def search(
        self,
        query: str,
        limit: int = 20,
        offset: int = 0,
    ) -> list[SearchResult]:
        """Full-text search across all indexed regulations.

        Uses SQLite FTS5 with BM25 ranking.
        Supports FTS5 query syntax:
          - "phrase search" (quotes for exact match)
          - AND (default between words)
          - OR
          - NOT
          - prefix* wildcard
        """
        # Sanitize: FTS5 can throw on special chars
        safe = re.sub(r'[^\w\u4e00-\u9fff"*() ]', " ", query, flags=re.UNICODE)
        safe = safe.strip()
        if not safe:
            return []

        # Space the query for FTS5 CJK tokenization
        spaced_query = self._space_cjk(safe)
        if not spaced_query:
            return []

        try:
            rows = self._conn.execute(
                """SELECT
                       c.doc_id, d.title, c.content, c.section,
                       rank
                   FROM chunks c
                   JOIN documents d ON d.id = c.doc_id
                   WHERE chunks MATCH ?
                   ORDER BY rank
                   LIMIT ? OFFSET ?""",
                (spaced_query, limit, offset),
            ).fetchall()
        except sqlite3.OperationalError:
            return []

        results = []
        for r in rows:
            # Unspace content for natural display
            content = self._unspace_cjk(r[2])
            results.append(SearchResult(
                doc_id=r[0],
                title=r[1],
                content=content,
                section=r[3],
                rank=r[4],
                query=query,
            ))
        return results

    def count(self, query: str) -> int:
        safe = re.sub(r'[^\w\u4e00-\u9fff"*() ]', " ", query, flags=re.UNICODE)
        safe = safe.strip()
        if not safe:
            return 0
        spaced_query = self._space_cjk(safe)
        if not spaced_query:
            return 0
        try:
            row = self._conn.execute(
                "SELECT COUNT(*) FROM chunks WHERE chunks MATCH ?",
                (spaced_query,),
            ).fetchone()
            return row[0] if row else 0
        except sqlite3.OperationalError:
            return 0

    # ── Helpers ────────────────────────────────────────────────────

    def _split_sections(self, text: str) -> list[tuple[str, str]]:
        """Split text by common Chinese document section markers."""
        # Split by 第X条, 第X章, 第X节
        pattern = re.compile(
            r"(第[一二三四五六七八九十百零〇\d]+[条款章节目编部分])",
        )
        parts = pattern.split(text)
        if len(parts) <= 1:
            return [("全文", text.strip())]

        sections = []
        current_title = "前言"
        for p in parts:
            p = p.strip()
            if not p:
                continue
            if re.match(r"第[一二三四五六七八九十百零〇\d]+[条款章节]", p):
                current_title = p
            else:
                sections.append((current_title, p))
        return sections

    def _chunk_text(self, text: str, size: int, overlap: int) -> list[str]:
        """Split text into overlapping chunks."""
        if len(text) <= size:
            return [text]
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            chunks.append(text[start:end])
            start += size - overlap
            if start >= len(text):
                break
        return chunks

    def _extract_pdf(self, path: Path) -> str:
        """Extract text from PDF using pypdf if available."""
        try:
            import pypdf
        except ImportError:
            raise ImportError(
                "PDF extraction requires pypdf:\n  pip install pypdf"
            )
        text_parts = []
        with open(path, "rb") as f:
            reader = pypdf.PdfReader(f)
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        return "\n".join(text_parts)

    def close(self):
        self._conn.close()
