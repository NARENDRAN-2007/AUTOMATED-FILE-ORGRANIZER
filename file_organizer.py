"""
Automated File Organizer
========================
Scans a directory, categorizes files by extension, and moves them
into organized subfolders. Supports dry-run, recursive scanning,
conflict resolution, and detailed logging.

Usage:
    python file_organizer.py /path/to/folder
    python file_organizer.py /path/to/folder --dry-run
    python file_organizer.py /path/to/folder --recursive
    python file_organizer.py /path/to/folder --log-file my.log
"""

import argparse
import logging
import shutil
import sys
from pathlib import Path


# ─── Extension → Category Mapping ────────────────────────────────────────────

CATEGORIES = {
    # Documents
    ".pdf":  "Documents",  ".doc":  "Documents", ".docx": "Documents",
    ".txt":  "Documents",  ".odt":  "Documents", ".rtf":  "Documents",
    ".md":   "Documents",  ".csv":  "Documents", ".xlsx": "Documents",
    ".xls":  "Documents",  ".pptx": "Documents", ".ppt":  "Documents",

    # Images
    ".jpg":  "Images", ".jpeg": "Images", ".png":  "Images",
    ".gif":  "Images", ".bmp":  "Images", ".svg":  "Images",
    ".webp": "Images", ".tiff": "Images", ".ico":  "Images", ".heic": "Images",

    # Videos
    ".mp4":  "Videos", ".mov": "Videos", ".avi":  "Videos",
    ".mkv":  "Videos", ".wmv": "Videos", ".flv":  "Videos", ".webm": "Videos",

    # Audio
    ".mp3":  "Audio", ".wav":  "Audio", ".aac": "Audio",
    ".flac": "Audio", ".ogg":  "Audio", ".m4a": "Audio", ".wma": "Audio",

    # Code
    ".py":   "Python_Code",
    ".js":   "Code", ".ts":   "Code", ".html": "Code", ".css":  "Code",
    ".java": "Code", ".c":    "Code", ".cpp":  "Code", ".cs":   "Code",
    ".go":   "Code", ".rs":   "Code", ".rb":   "Code", ".php":  "Code",
    ".sh":   "Code", ".bat":  "Code", ".json": "Code", ".xml":  "Code",
    ".yaml": "Code", ".yml":  "Code", ".toml": "Code", ".sql":  "Code",

    # Archives
    ".zip": "Archives", ".tar": "Archives", ".gz":  "Archives",
    ".rar": "Archives", ".7z":  "Archives", ".bz2": "Archives", ".xz": "Archives",

    # Executables
    ".exe": "Executables", ".msi": "Executables", ".dmg": "Executables",
    ".deb": "Executables", ".rpm": "Executables", ".apk": "Executables",

    # Fonts
    ".ttf": "Fonts", ".otf": "Fonts", ".woff": "Fonts", ".woff2": "Fonts",
}

# Don't re-organize files already inside a category folder
CATEGORY_NAMES = set(CATEGORIES.values()) | {"Other"}


# ─── Logging Setup ────────────────────────────────────────────────────────────

def setup_logging(log_file):
    logger = logging.getLogger("file_organizer")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console — INFO and above
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File — DEBUG and above (full detail)
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger


# ─── Conflict Resolution ──────────────────────────────────────────────────────

def resolve_conflict(target_path):
    """
    If the destination file already exists, append (1), (2), ...
    e.g.  report.txt  →  report(1).txt  →  report(2).txt
    """
    if not target_path.exists():
        return target_path

    stem, suffix, parent = target_path.stem, target_path.suffix, target_path.parent
    counter = 1
    while True:
        new_path = parent / f"{stem}({counter}){suffix}"
        if not new_path.exists():
            return new_path
        counter += 1


# ─── Core Organizer ───────────────────────────────────────────────────────────

def organize(source, dry_run, recursive, logger):
    stats = {"moved": 0, "skipped": 0, "errors": 0}
    prefix = "[DRY-RUN] " if dry_run else ""
    pattern = "**/*" if recursive else "*"

    for item in sorted(source.glob(pattern)):

        # Skip non-files and symlinks
        if not item.is_file() or item.is_symlink():
            continue

        # Skip files already inside a category folder
        if item.parent.name in CATEGORY_NAMES:
            logger.debug(f"Already organized, skipping: {item.relative_to(source)}")
            stats["skipped"] += 1
            continue

        # Skip log files
        if item.suffix == ".log":
            logger.debug(f"Skipping log file: {item.name}")
            stats["skipped"] += 1
            continue

        ext         = item.suffix.lower()
        category    = CATEGORIES.get(ext, "Other")
        target_dir  = source / category
        target_path = resolve_conflict(target_dir / item.name)
        renamed     = target_path.name != item.name

        try:
            if not dry_run:
                target_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(item), str(target_path))

            rename_note = f"  (renamed → {target_path.name})" if renamed else ""
            logger.info(f"{prefix}Moved: {item.name:<40} → {category}/{rename_note}")
            stats["moved"] += 1

        except PermissionError:
            logger.error(f"Permission denied: {item}")
            stats["errors"] += 1
        except FileNotFoundError:
            logger.error(f"File not found (already moved?): {item}")
            stats["errors"] += 1
        except OSError as e:
            logger.error(f"OS error moving {item.name}: {e}")
            stats["errors"] += 1
        except Exception as e:
            logger.error(f"Unexpected error moving {item.name}: {e}")
            stats["errors"] += 1

    return stats


# ─── CLI Entry Point ──────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Automated File Organizer — sort files into folders by type.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python file_organizer.py ~/Downloads
  python file_organizer.py ~/Downloads --dry-run
  python file_organizer.py ~/Downloads --recursive
  python file_organizer.py ~/Downloads --log-file my_run.log
        """
    )
    parser.add_argument("source",     help="Directory to organize")
    parser.add_argument("--dry-run",  action="store_true",
                        help="Preview changes without moving any files")
    parser.add_argument("--recursive", action="store_true",
                        help="Also scan subdirectories")
    parser.add_argument("--log-file", default="organizer.log",
                        help="Log file path (default: organizer.log)")
    args = parser.parse_args()

    source = Path(args.source).resolve()
    if not source.exists():
        print(f"ERROR: Path does not exist: {source}")
        sys.exit(1)
    if not source.is_dir():
        print(f"ERROR: Not a directory: {source}")
        sys.exit(1)

    logger = setup_logging(args.log_file)
    mode   = "DRY-RUN  (no files will be moved)" if args.dry_run else "LIVE"

    logger.info("=" * 60)
    logger.info(f"  File Organizer  |  Mode : {mode}")
    logger.info(f"  Source          : {source}")
    logger.info(f"  Recursive       : {args.recursive}")
    logger.info("=" * 60)

    stats = organize(source, args.dry_run, args.recursive, logger)

    logger.info("=" * 60)
    logger.info("  SUMMARY REPORT")
    logger.info("=" * 60)
    logger.info(f"  Files moved / previewed : {stats['moved']}")
    logger.info(f"  Files skipped           : {stats['skipped']}")
    logger.info(f"  Errors                  : {stats['errors']}")
    logger.info(f"  Full log saved to       : {args.log_file}")
    logger.info("=" * 60)

    if stats["errors"] > 0:
        logger.warning("Some files could not be moved. Check the log for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
