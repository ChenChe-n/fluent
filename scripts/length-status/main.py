"""
代码长度状态工具
检查项目中所有文本文件的行数，标记超过阈值的文件。
可通过 config.json 配置排除目录和行数阈值。
"""

import os
import json
import sys
import argparse
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

ALWAYS_EXCLUDE = {".git", "__pycache__", "node_modules"}

# 已知的文本文件扩展名
_TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".vue", ".svelte",
    ".java", ".kt", ".scala", ".groovy", ".c", ".cpp", ".h", ".hpp",
    ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".m", ".mm",
    ".html", ".css", ".scss", ".sass", ".less",
    ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".md", ".rst", ".txt", ".csv", ".tsv",
    ".sh", ".bash", ".zsh", ".fish", ".ps1", ".bat",
    ".sql", ".graphql", ".gql", ".tex", ".sty", ".cls",
    ".lua", ".r", ".pl", ".pm", ".tcl",
    ".ex", ".exs", ".erl", ".hrl",
    ".hs", ".elm", ".clj", ".cljs", ".cljc", ".edn",
    ".dockerfile", ".makefile", ".cmake", ".gradle",
    ".env", ".gitignore", ".editorconfig",
    ".conf", ".service", ".socket",
}

# 无扩展名但属于文本文件的基础文件名
_KNOWN_TEXT_NAMES = {
    "makefile", "dockerfile", "license", "changelog", "readme",
    "authors", "contributing", "codeowners",
}


def load_config():
    """加载 config.json 配置"""
    config_path = SCRIPT_DIR / "config.json"
    config = {"exclude_dirs": [], "threshold": 200}
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for d in data.get("exclude_dirs", []):
                config["exclude_dirs"].append(d)
            config["threshold"] = data.get("threshold", 200)
        except (json.JSONDecodeError, IOError):
            pass
    return config


def should_skip_dir(dirname, exclude_dirs, extra_exclude):
    """判断目录是否应该跳过"""
    all_exclude = ALWAYS_EXCLUDE | set(exclude_dirs) | extra_exclude
    return dirname in all_exclude or dirname.startswith(".")


def is_text_file(filename):
    """根据扩展名和基础名判断是否可能是文本文件"""
    name_lower = filename.lower()
    basename = os.path.splitext(name_lower)[0]
    if basename in _KNOWN_TEXT_NAMES:
        return True
    return os.path.splitext(name_lower)[1] in _TEXT_EXTENSIONS


def check_lengths(root_dir, exclude_dirs, threshold, extra_exclude):
    """检查目录下所有文本文件的行数，返回 [{file, lines, status}]"""
    results = []
    root = Path(root_dir).resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if not should_skip_dir(d, exclude_dirs, extra_exclude)
        ]
        for filename in filenames:
            if not is_text_file(filename):
                continue
            filepath = os.path.join(dirpath, filename)
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    line_count = sum(1 for _ in f)
                results.append({
                    "file": os.path.relpath(filepath, root),
                    "lines": line_count,
                    "status": "FAIL" if line_count > threshold else "OK",
                })
            except (IOError, UnicodeDecodeError, PermissionError):
                continue
    return results


def main():
    parser = argparse.ArgumentParser(description="代码长度状态工具 - 检查文件行数是否超过阈值")
    parser.add_argument("directory", nargs="?", default=".", help="检查目录（默认当前目录）")
    parser.add_argument("--threshold", type=int, default=None, help="行数阈值（默认使用 config.json 的值）")
    parser.add_argument("--exclude", nargs="*", default=[], help="额外排除的目录")
    parser.add_argument("--fail-only", action="store_true", help="仅显示超标的文件")
    parser.add_argument("--sort-by-lines", action="store_true", help="按行数降序排列")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出完整数据（适合管道处理）")
    args = parser.parse_args()

    config = load_config()
    exclude_dirs = config["exclude_dirs"]
    threshold = args.threshold if args.threshold is not None else config["threshold"]
    extra_exclude = set(args.exclude)
    root_dir = os.path.abspath(args.directory)
    results = check_lengths(root_dir, exclude_dirs, threshold, extra_exclude)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2), file=sys.stdout)
        ok_count = sum(1 for r in results if r["status"] == "OK")
        fail_count = sum(1 for r in results if r["status"] == "FAIL")
        print(
            f"目录: {root_dir}, 阈值: {threshold} 行, "
            f"排除: {sorted(set(exclude_dirs) | extra_exclude)}, "
            f"总计: {len(results)} 文件, 合格: {ok_count}, 超标: {fail_count}",
            file=sys.stderr,
        )
        return

    print(f"检查目录: {root_dir}", file=sys.stderr)
    print(f"行数阈值: {threshold} 行", file=sys.stderr)
    print(f"排除目录: {set(exclude_dirs) | extra_exclude}", file=sys.stderr)
    print("-" * 60)

    if not results:
        print("未找到任何文本文件。")
        return

    if args.sort_by_lines:
        results.sort(key=lambda x: x["lines"], reverse=True)
    else:
        results.sort(key=lambda x: x["file"])

    display = [r for r in results if r["status"] == "FAIL"] if args.fail_only else results
    max_file_len = max((len(r["file"]) for r in display), default=40)

    for r in display:
        marker = "FAIL" if r["status"] == "FAIL" else "OK  "
        print(f"  {marker}  {r['file']:<{max_file_len}s}  {r['lines']:5d} 行")

    ok_count = sum(1 for r in results if r["status"] == "OK")
    fail_count = sum(1 for r in results if r["status"] == "FAIL")

    print("-" * 60)
    print(f"总计: {len(results)} 个文件, 合格: {ok_count}, 超标: {fail_count}（阈值 {threshold} 行）")
    if fail_count > 0:
        print("\n超标文件:")
        for r in results:
            if r["status"] == "FAIL":
                print(f"  - {r['file']} ({r['lines']} 行)")


if __name__ == "__main__":
    main()
