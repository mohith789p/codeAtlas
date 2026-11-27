"""
Code Chunking Service
=====================
Syntax-aware code decomposition with citation metadata and context enrichment.
Powered by LangChain's RecursiveCharacterTextSplitter with language-specific grammars.
"""

import hashlib
from pathlib import Path
from typing import List, Optional

from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

from app.core.config import settings
from app.models.indexing import CodeChunk, CodeMetadata, FileMetadata
from app.utils.language_config import EXTENSION_TO_LANGUAGE, get_comment_prefix


def _get_text_splitter(
    language: str,
    chunk_chars: int,
    overlap_chars: int,
) -> RecursiveCharacterTextSplitter:
    """Instantiates a syntax-aware text splitter tailored to the programming language."""
    target_lang = EXTENSION_TO_LANGUAGE.get(language.lower())
    if target_lang:
        return RecursiveCharacterTextSplitter.from_language(
            language=Language(target_lang),
            chunk_size=chunk_chars,
            chunk_overlap=overlap_chars,
        )
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_chars,
        chunk_overlap=overlap_chars,
    )


def _build_chunk(
    repo_id: str,
    file_info: FileMetadata,
    code: str,
    clean_code: str,
    start_char: int,
    comment_prefix: str,
) -> CodeChunk:
    """Builds a CodeChunk with coordinates, breadcrumbs, and a deterministic hash."""
    end_char = min(len(code), start_char + len(clean_code))
    start_line = code.count("\n", 0, start_char) + 1
    end_line = code.count("\n", 0, end_char) + 1

    file_stem = Path(file_info.relative_path).stem
    breadcrumb = f"{file_stem}:L{start_line}-L{end_line}"
    chunk_text = f"{comment_prefix} Context: {breadcrumb}\n{clean_code}"

    chunk_id = hashlib.sha256(
        f"{repo_id}{file_info.relative_path}{start_line}{end_line}{clean_code}".encode("utf-8")
    ).hexdigest()[:24]

    return CodeChunk(
        chunk_id=chunk_id,
        repo_id=repo_id,
        code=clean_code,
        context="",
        text=chunk_text,
        metadata=CodeMetadata(
            file_path=file_info.relative_path,
            start_line=start_line,
            end_line=end_line,
            start_byte=len(code[:start_char].encode("utf-8")),
            end_byte=len(code[:end_char].encode("utf-8")),
            scope_path=breadcrumb,
            language=file_info.language,
            element_type="block",
        ),
        token_count=max(1, int(len(chunk_text) / settings.chars_per_token)),
    )


def chunk_source_file(
    repo_id: str,
    file_info: FileMetadata,
    max_chunk_tokens: Optional[int] = None,
) -> List[CodeChunk]:
    """Chunks a source file and returns citation-aware code chunks."""
    try:
        code = Path(file_info.absolute_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    if not code.strip():
        return []

    chunk_tokens = max_chunk_tokens or settings.chunk_max_tokens
    chunk_chars = int(chunk_tokens * settings.chars_per_token)
    overlap_tokens = min(settings.chunk_overlap_tokens, int(chunk_tokens * 0.2))
    overlap_chars = int(overlap_tokens * settings.chars_per_token)

    raw_chunks = _get_text_splitter(file_info.language, chunk_chars, overlap_chars).split_text(code)
    comment_prefix = get_comment_prefix(file_info.language)

    chunks: List[CodeChunk] = []
    search_pos = 0

    for raw in raw_chunks:
        clean_code = raw.strip()
        if not clean_code:
            continue

        pos = code.find(clean_code, search_pos)
        if pos == -1:
            pos = code.find(clean_code[:30].strip(), search_pos)
        pos = max(pos, search_pos)

        chunks.append(_build_chunk(repo_id, file_info, code, clean_code, pos, comment_prefix))
        search_pos = pos + 1

    return chunks