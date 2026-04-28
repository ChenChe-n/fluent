---
name: find-func
description: 在项目中搜索所有函数定义，支持 Python/JS/TS/Go/Rust/Java/C/C++/C# 等多种语言。输出完整数据，配合管道筛选。
---

# 函数查询工具

在项目中搜索所有函数定义，输出函数名、所在文件和行号。

## 支持的语言

Python、JavaScript、TypeScript、JSX/TSX、Java、Go、Rust、C、C++、C#。

## 配置

通过 `config.json` 中的 `exclude_dirs` 配置排除的目录，工具会自动跳过这些目录。

## 用法

```bash
# 搜索当前目录
python main.py

# 搜索指定目录
python main.py src/

# 额外排除目录
python main.py . --exclude tests docs
```

## 输出完整数据 + 管道筛选

工具默认输出**完整的搜索结果**，不做截断或内置过滤（排除目录除外）。需要筛选时，通过 Unix 管道配合标准工具即可，灵活且可组合。

### 管道示例

```bash
# 输出 JSON 格式，配合 jq 筛选
python main.py --json | jq '.[] | select(.file | startswith("src/"))'

# 搜索含特定关键字的函数名
python main.py | grep -i "handler"

# 仅查看 Python 文件中的函数
python main.py --json | jq '.[] | select(.file | endswith(".py"))'

# 统计各文件的函数数量
python main.py --json | jq 'group_by(.file) | map({file: .[0].file, count: length})'

# 按文件分组显示
python main.py --group-by-file
```

### 输出格式

- **默认（文本）**: 人类可读的表格格式，完整输出所有结果
- **`--json`**: 机器可读 JSON，每项含 `name`、`returns`、`file`、`line` 四个字段

> 诊断信息（搜索目录、排除目录、结果数量）输出到 stderr，不干扰管道数据流。
