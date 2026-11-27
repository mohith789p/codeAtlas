
# Lockfiles and excluded filenames
EXCLUDED_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
    "mix.lock",
    "pipfile.lock",
}


# Generated, bundled, and minified file suffixes
EXCLUDED_SUFFIXES = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".bundle.css",
    ".map",
    ".pb.go",
    "_pb2.py",
    "_pb2_grpc.py",
    ".g.dart",
    ".generated.ts",
    ".generated.js",
    ".designer.cs",
)


# Directories excluded during repository extraction and indexing
EXCLUDED_DIRECTORIES = {
    "node_modules",
    "vendor",
    "third_party",
    "dist",
    "build",
    "target",
    "out",
    "__pycache__",
    ".git",
    ".github",
    ".next",
    ".nuxt",
    ".venv",
    "venv",
    "coverage",
    ".pytest_cache",
    "__snapshots__",
}


# File extensions excluded during repository extraction
EXCLUDED_EXTENSIONS = {
    # Images & Media
    ".png", ".jpg", ".jpeg", ".gif", ".ico",
    ".svg", ".webp", ".mp4", ".mov", ".avi",
    ".mp3", ".wav",

    # Archives & Binaries
    ".zip", ".tar", ".gz", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".class",
    ".pyc", ".wasm", ".pdf",
}


# Maximum allowed source file size (5 MB)
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
