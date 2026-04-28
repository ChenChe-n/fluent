"""
类型查询工具
在项目中搜索类型定义（类、结构体、接口、枚举、类型别名等）。
可通过 config.json 配置排除目录。
"""

import os
import re
import json
import sys
import argparse
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

# 各语言类型定义的正则模式 — 每个扩展名对应 (pattern, kind) 列表
_PATTERNS = {
    ".py": [
        (re.compile(r"^\s*class\s+(\w+)\s*[:(]"), "class"),
    ],
    ".js": [
        (re.compile(r"^\s*(?:export\s+)?class\s+(\w+)\s*(?:extends\s+\w+)?\s*\{"), "class"),
    ],
    ".ts": [
        (re.compile(r"^\s*(?:export\s+)?(?:abstract\s+)?class\s+(\w+)"), "class"),
        (re.compile(r"^\s*(?:export\s+)?interface\s+(\w+)"), "interface"),
        (re.compile(r"^\s*(?:export\s+)?type\s+(\w+)\s*="), "type"),
        (re.compile(r"^\s*(?:export\s+)?(?:const\s+)?enum\s+(\w+)"), "enum"),
    ],
    ".java": [
        (re.compile(r"^\s*(?:public\s+)?(?:abstract\s+)?(?:final\s+)?class\s+(\w+)"), "class"),
        (re.compile(r"^\s*(?:public\s+)?interface\s+(\w+)"), "interface"),
        (re.compile(r"^\s*(?:public\s+)?enum\s+(\w+)"), "enum"),
        (re.compile(r"^\s*(?:public\s+)?record\s+(\w+)"), "record"),
    ],
    ".go": [
        (re.compile(r"^\s*type\s+(\w+)\s+struct\s*\{"), "struct"),
        (re.compile(r"^\s*type\s+(\w+)\s+interface\s*\{"), "interface"),
        (re.compile(r"^\s*type\s+(\w+)\s*=\s*"), "type"),
        (re.compile(r"^\s*type\s+(\w+)\s+\w+"), "type"),
    ],
    ".rs": [
        (re.compile(r"^\s*(?:pub\s+)?struct\s+(\w+)"), "struct"),
        (re.compile(r"^\s*(?:pub\s+)?enum\s+(\w+)"), "enum"),
        (re.compile(r"^\s*(?:pub\s+)?trait\s+(\w+)"), "trait"),
        (re.compile(r"^\s*(?:pub\s+)?type\s+(\w+)\s*="), "type"),
        (re.compile(r"^\s*(?:pub\s+)?union\s+(\w+)"), "union"),
    ],
    ".c": [
        (re.compile(r"^\s*#define\s+(\w+)"), "define"),
        (re.compile(r"^\s*(?:typedef\s+)?struct\s+(\w+)\s*(?:\{|$)"), "struct"),
        (re.compile(r"^\s*(?:typedef\s+)?enum\s+(\w+)\s*(?:\{|$)"), "enum"),
        (re.compile(r"^\s*(?:typedef\s+)?union\s+(\w+)\s*(?:\{|$)"), "union"),
        (re.compile(r"^\s*typedef\s+.*\s+(\w+)\s*;"), "typedef"),
    ],
    ".cpp": [
        (re.compile(r"^\s*#define\s+(\w+)"), "define"),
        (re.compile(r"^\s*(?:template\s*<[^>]*>\s*)?class\s+(\w+)"), "class"),
        (re.compile(r"^\s*(?:template\s*<[^>]*>\s*)?struct\s+(\w+)"), "struct"),
        (re.compile(r"^\s*(?:enum\s+)?(?:class\s+)?(\w+)\s*(?::\s*\w+\s*)?\{"), "enum"),
        (re.compile(r"^\s*typedef\s+.*\s+(\w+)\s*;"), "typedef"),
        (re.compile(r"^\s*using\s+(\w+)\s*="), "type"),
        (re.compile(r"^\s*(?:typedef\s+)?union\s+(\w+)\s*(?:\{|$)"), "union"),
    ],
}
# 复用规则：.h 复用 .cpp（二者模式相同），.tsx/.jsx 复用 .ts/.js
_PATTERNS[".h"] = _PATTERNS[".cpp"]
_PATTERNS.update({".tsx": _PATTERNS[".ts"], ".jsx": _PATTERNS[".js"],
    ".hpp": _PATTERNS[".cpp"], ".cxx": _PATTERNS[".cpp"],
    ".cc": _PATTERNS[".cpp"], ".hh": _PATTERNS[".cpp"]})

ALWAYS_EXCLUDE = {".git", "__pycache__", "node_modules"}

# 容易被正则误匹配的关键字
_KEYWORDS = {
    "if", "while", "for", "switch", "catch", "return", "throw", "new",
    "delete", "else", "using", "namespace", "import", "from", "typeof",
    "instanceof", "public", "private", "protected", "static", "final",
    "abstract", "export", "default", "async", "await", "yield",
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


def find_types(root_dir, exclude_dirs, extra_exclude):
    """搜索指定目录下所有类型定义，返回 [{name, kind, file, line}]"""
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
                    for pattern, kind in _PATTERNS[ext]:
                        match = pattern.search(line)
                        if match:
                            name = match.group(1)
                            if name in _KEYWORDS:
                                continue
                            # Python/TS 中 class 名应以大写开头，过滤掉变量误匹配
                            skip_lower = ext in (".py", ".ts", ".tsx") and kind == "class" and name[0].islower()
                            if not skip_lower:
                                results.append({
                                    "name": name,
                                    "kind": kind,
                                    "file": os.path.relpath(filepath, root),
                                    "line": i,
                                })
                                break
            except (IOError, UnicodeDecodeError):
                continue
    return results


def main():
    parser = argparse.ArgumentParser(description="类型查询工具 - 搜索项目中的类型定义")
    parser.add_argument("directory", nargs="?", default=".", help="搜索目录（默认当前目录）")
    parser.add_argument("--exclude", nargs="*", default=[], help="额外排除的目录")
    parser.add_argument("--group-by-file", action="store_true", help="按文件分组显示")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出完整数据（适合管道处理）")
    args = parser.parse_args()

    exclude_dirs = load_config()
    extra_exclude = set(args.exclude)
    root_dir = os.path.abspath(args.directory)
    results = find_types(root_dir, exclude_dirs, extra_exclude)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2), file=sys.stdout)
        print(
            f"搜索目录: {root_dir}, 排除: {sorted(exclude_dirs | extra_exclude)}, "
            f"共 {len(results)} 个类型",
            file=sys.stderr,
        )
        return

    print(f"搜索目录: {root_dir}", file=sys.stderr)
    print(f"排除目录: {exclude_dirs | extra_exclude}", file=sys.stderr)
    print("-" * 60)

    if not results:
        print("未找到任何类型定义。")
        return

    if args.group_by_file:
        current_file = None
        for r in sorted(results, key=lambda x: (x["file"], x["line"])):
            if r["file"] != current_file:
                current_file = r["file"]
                print(f"\n📄 {current_file}")
            print(f"   第{r['line']:4d}行: [{r['kind']:9s}] {r['name']}")
    else:
        for r in sorted(results, key=lambda x: x["name"]):
            print(f"  [{r['kind']:9s}] {r['name']:30s}  {r['file']}:{r['line']}")

    print(f"\n共找到 {len(results)} 个类型定义。")


if __name__ == "__main__":
    main()
