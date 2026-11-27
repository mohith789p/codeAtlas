"""
Language & Indexing Configuration
=================================
Centralized mappings for file extensions, canonical language identifiers,
LangChain Language enums, and syntax comment tokens.
"""

from typing import Dict, Set
from langchain_text_splitters import Language

# File extension to canonical language identifier
EXTENSION_TO_LANGUAGE: Dict[str, str] = {
    # Systems & Application Languages
    ".py": "python",
    ".pyw": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".cs": "c_sharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".scala": "scala",
    ".dart": "dart",

    # Scripting & Shell
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".ps1": "powershell",
    ".lua": "lua",

    # Web & Query
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "css",
    ".sass": "css",
    ".less": "css",
    ".sql": "sql",

    # Data & Configuration
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".markdown": "markdown",
    ".xml": "xml",
}


# Canonical language identifier to LangChain Language enum
LANGUAGE_TO_SPLITTER: Dict[str, Language] = {
    "python": Language.PYTHON,
    "typescript": Language.TS,
    "javascript": Language.JS,
    "go": Language.GO,
    "rust": Language.RUST,
    "java": Language.JAVA,
    "c": Language.C,
    "cpp": Language.CPP,
    "c_sharp": Language.CSHARP,
    "ruby": Language.RUBY,
    "php": Language.PHP,
    "swift": Language.SWIFT,
    "kotlin": Language.KOTLIN,
    "scala": Language.SCALA,
    "powershell": Language.POWERSHELL,
    "lua": Language.LUA,
    "html": Language.HTML,
    "markdown": Language.MARKDOWN,
    "latex": Language.LATEX,
    "proto": Language.PROTO,
    "elixir": Language.ELIXIR,
    "haskell": Language.HASKELL,
}


# Languages using hash-style comments
HASH_COMMENT_LANGUAGES: Set[str] = {
    "python",
    "ruby",
    "bash",
    "yaml",
    "toml",
    "powershell",
    "perl",
    "r",
}

# Languages using dash-style comments
DASH_COMMENT_LANGUAGES: Set[str] = {
    "sql",
    "lua",
    "haskell",
}


def get_comment_prefix(language: str) -> str:
    """Return the single-line comment token for a language."""
    language = language.lower()

    if language in HASH_COMMENT_LANGUAGES:
        return "#"

    if language in DASH_COMMENT_LANGUAGES:
        return "--"

    return "//"