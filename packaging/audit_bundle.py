"""Read-only dependency and PyInstaller onedir inventory."""

import argparse
import ast
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = {
    "pyside6", "pyside6-addons", "pyside6-pdf", "pyside6-webengine",
    "python-vlc", "torch", "torchvision", "torchaudio", "transformers",
}
LEGACY = re.compile(r"\b(web_backend|vlc_backend|live_worker)\b")


def installed_packages():
    packages = {}
    for dist in distributions():
        name = dist.metadata["Name"]
        if name:
            packages[name] = dist.version
    return dict(sorted(packages.items(), key=lambda entry: entry[0].lower()))


def legacy_references():
    files = [ROOT / "main.py", ROOT / "lumen.spec", *sorted((ROOT / "app").rglob("*.py"))]
    references = []
    for path in files:
        source = path.read_text(encoding="utf-8-sig")
        for node in ast.walk(ast.parse(source, filename=str(path))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                segment = ast.get_source_segment(source, node) or ""
            elif path.suffix == ".spec" and isinstance(node, ast.Constant) and isinstance(node.value, str):
                segment = node.value
            else:
                continue
            if LEGACY.search(segment):
                references.append({"file": path.relative_to(ROOT).as_posix(),
                                   "line": node.lineno, "reference": segment})
    return sorted(references, key=lambda entry: (entry["file"], entry["line"]))


def bundle_inventory(bundle):
    files = [{"path": path.relative_to(bundle).as_posix(), "bytes": path.stat().st_size}
             for path in bundle.rglob("*") if path.is_file() and not path.is_symlink()]
    files.sort(key=lambda entry: (-entry["bytes"], entry["path"]))
    return {
        "directory": str(bundle.resolve()),
        "bytes": sum(entry["bytes"] for entry in files),
        "file_count": len(files),
        "symlink_count": sum(path.is_symlink() for path in bundle.rglob("*")),
        "files": files,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Existing dist/Lumen directory")
    args = parser.parse_args()
    if args.bundle is not None and not args.bundle.is_dir():
        parser.error(f"bundle directory does not exist: {args.bundle}")

    packages = installed_packages()
    candidates = {name: version for name, version in packages.items()
                  if re.sub(r"[-_.]+", "-", name.lower()) in CANDIDATES}
    report = {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "installed": packages,
        "installed_review_candidates": candidates,
        "legacy_references": legacy_references(),
        "bundle": bundle_inventory(args.bundle) if args.bundle is not None else None,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
