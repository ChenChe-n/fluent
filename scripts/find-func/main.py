"""
函数查询工具
在项目中搜索函数定义，支持多种编程语言。
可通过 config.json 配置排除目录。
"""

import os
import re
import json
import sys
import argparse
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

# 各语言函数定义的正则模式 — 每个扩展名对应一组正则
_PATTERNS = {
    ".py": [
        re.compile(r"^\s*def\s+(\w+)\s*\("),
        re.compile(r"^\s*async\s+def\s+(\w+)\s*\("),
    ],
    ".js": [
        re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\("),
        re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:\(|async\s*\(|function)"),
        re.compile(r"^\s*(?:static\s+)?(?:async\s+)?(\w+)\s*\([^)]*\)\s*\{"),
    ],
    ".ts": [
        re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\("),
        re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:\(|async\s*\(|function)"),
        re.compile(r"^\s*(?:static\s+)?(?:async\s+)?(\w+)\s*\([^)]*\)\s*[:{]"),
    ],
    ".java": [
        re.compile(r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:final\s+)?\w+(?:<[^>]+>)?\s+(\w+)\s*\([^)]*\)\s*(?:throws[^{]*)?\{"),
    ],
    ".go": [
        re.compile(r"^\s*func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\("),
    ],
    ".rs": [
        re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*[<(]"),
    ],
    ".c": [
        re.compile(r"^\s*(?:static\s+)?(?:inline\s+)?\w+(?:\s*\*?)\s+(\w+)\s*\([^)]*\)\s*\{"),
    ],
    ".cpp": [
        re.compile(r"^\s*(?:static\s+)?(?:inline\s+)?(?:virtual\s+)?\w+(?:\s*\*?)(?:::\w+)?\s+(\w+)\s*\([^)]*\)\s*(?:const\s*)?(?:override\s*)?(?:noexcept\s*)?\{"),
    ],
    ".h": [
        re.compile(r"^\s*(?:static\s+)?(?:inline\s+)?(?:virtual\s+)?\w+(?:\s*\*?)\s+(\w+)\s*\([^)]*\)\s*(?:const\s*)?;"),
    ],
    ".cs": [
        re.compile(r"^\s*(?:public|private|protected|internal)?\s*(?:static\s+)?(?:virtual\s+)?(?:override\s+)?(?:async\s+)?\w+(?:<[^>]+>)?\s+(\w+)\s*\([^)]*\)\s*(?:where[^{]*)?\{"),
    ],
}
# .tsx/.jsx/.hpp/.cxx/.cc/.hh 复用对应规则
_PATTERNS.update({".tsx": _PATTERNS[".ts"], ".jsx": _PATTERNS[".js"],
    ".hpp": _PATTERNS[".h"], ".cxx": _PATTERNS[".cpp"], ".cc": _PATTERNS[".cpp"],
    ".hh": _PATTERNS[".h"]})

ALWAYS_EXCLUDE = {".git", "__pycache__", "node_modules"}

# 容易被正则误匹配的编程语言关键字
_KEYWORDS = {
    "if", "while", "for", "switch", "catch", "return", "throw", "new",
    "delete", "else", "class", "struct", "enum", "interface", "using",
    "namespace", "import", "from", "assert", "with", "typeof", "instanceof",
}


def load_config():
    """加载 config.json 中的排除目录配置"""
    config_path = SCRIPT_DIR / "config.json"
    exclude_dirs = set()
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            for d in config.get("exclude_dirs", []):
                exclude_dirs.add(d)
        except (json.JSONDecodeError, IOError):
            pass
    return exclude_dirs


def should_skip_dir(dirname, exclude_dirs, extra_exclude):
    """判断目录是否应该跳过"""
    all_exclude = ALWAYS_EXCLUDE | exclude_dirs | extra_exclude
    return dirname in all_exclude or dirname.startswith(".")


def _return_type(line, ext, name):
    """从函数定义行提取返回值类型，无法确定时返回 '-'"""
    s = line.strip()
    # Python / Rust: def fn(...) -> Type
    if ext in (".py", ".rs"):
        m = re.search(r"\)\s*->\s*([^\s:{]+)", s)
        if m:
            return m.group(1)
    # TypeScript: function(...): Type 或 const x = (...): Type =>
    elif ext in (".ts", ".tsx"):
        m = re.search(r"\)\s*:\s*([^={]+?)\s*(?:=>|\{|$)", s)
        if m:
            return m.group(1).strip()
    # Go: func name(...) Type 或 func name(...) (Type1, error)
    elif ext == ".go":
        m = re.search(r"\)\s*(\([^)]+\)|\S+)", s)
        if m:
            return m.group(1)
    # C-style: ReturnType 在函数名之前
    elif ext in (".java", ".c", ".cpp", ".cs", ".h", ".hpp", ".cxx", ".cc", ".hh"):
        modifiers = r"(public|private|protected|internal|static|final|virtual|override|inline|const|async|extern|volatile|register|auto)\s+"
        before = re.sub(modifiers, "", s, flags=re.IGNORECASE)
        m = re.match(r"([\w<>,.\[\]\s]+?)\s+" + re.escape(name) + r"\s*\(", before)
        if m:
            return m.group(1).strip()
    return "-"


def find_functions(root_dir, exclude_dirs, extra_exclude):
    """搜索指定目录下所有函数定义，返回 [{name, returns, file, line}]"""
    results = []
    root = Path(root_dir).resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if not should_skip_dir(d, exclude_dirs, extra_exclude)
        ]
        for filename in filenames:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in _PATTERNS:
                continue
            filepath = os.path.join(dirpath, filename)
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
                for i, line in enumerate(lines, start=1):
                    for pattern in _PATTERNS[ext]:
                        match = pattern.match(line)
                        if match:
                            func_name = match.group(1)
                            if func_name in _KEYWORDS:
                                continue
                            results.append({
                                "name": func_name,
                                "returns": _return_type(line, ext, func_name),
                                "file": os.path.relpath(filepath, root),
                                "line": i,
                            })
                            break
            except (IOError, UnicodeDecodeError):
                continue
    return results


def main():
    parser = argparse.ArgumentParser(description="函数查询工具 - 搜索项目中的函数定义")
    parser.add_argument("directory", nargs="?", default=".", help="搜索目录（默认当前目录）")
    parser.add_argument("--exclude", nargs="*", default=[], help="额外排除的目录")
    parser.add_argument("--group-by-file", action="store_true", help="按文件分组显示")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出完整数据（适合管道处理）")
    args = parser.parse_args()

    exclude_dirs = load_config()
    extra_exclude = set(args.exclude)
    root_dir = os.path.abspath(args.directory)
    results = find_functions(root_dir, exclude_dirs, extra_exclude)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2), file=sys.stdout)
        print(
            f"搜索目录: {root_dir}, 排除: {sorted(exclude_dirs | extra_exclude)}, "
            f"共 {len(results)} 个函数",
            file=sys.stderr,
        )
        return

    print(f"搜索目录: {root_dir}", file=sys.stderr)
    print(f"排除目录: {exclude_dirs | extra_exclude}", file=sys.stderr)
    print("-" * 60)

    if not results:
        print("未找到任何函数定义。")
        return

    if args.group_by_file:
        current_file = None
        for r in sorted(results, key=lambda x: (x["file"], x["line"])):
            if r["file"] != current_file:
                current_file = r["file"]
                print(f"\n📄 {current_file}")
            ret = f" -> {r['returns']}" if r['returns'] != '-' else ""
            print(f"   第{r['line']:4d}行: {r['name']}(){ret}")
    else:
        for r in sorted(results, key=lambda x: x["name"]):
            ret = f" -> {r['returns']}" if r['returns'] != '-' else ""
            print(f"  {r['name']:30s}  {r['file']}:{r['line']}{ret}")

    print(f"\n共找到 {len(results)} 个函数定义。")


if __name__ == "__main__":
    main()
