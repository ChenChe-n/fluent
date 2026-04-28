---
name: find-type
description: 在项目中搜索所有类型定义（类、结构体、接口、枚举、类型别名等），支持 Python/JS/TS/Java/Go/Rust/C/C++/C# 等多种语言。输出完整数据，配合管道筛选。
---

# 类型查询工具

在项目中搜索所有类型定义，输出类型名、种类（class/struct/interface/enum/type/…）、所在文件和行号。

## 支持的类型和语言

| 语言 | 类型种类 |
|---|---|
| Python | `class` |
| JavaScript | `class` |
| TypeScript | `class`, `interface`, `type`, `enum` |
| Java | `class`, `interface`, `enum`, `record` |
| Go | `struct`, `interface`, `type` |
| Rust | `struct`, `enum`, `trait`, `type`, `union` |
| C | `struct`, `enum`, `union`, `typedef`, `define` |
| C++ | `class`, `struct`, `enum`, `typedef`, `type`, `union`, `define` |
| C# | `class`, `struct`, `interface`, `enum`, `record` |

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
# 输出 JSON，配合 jq 筛选特定种类
python main.py --json | jq '.[] | select(.kind == "interface")'

# 搜索含特定关键字的类型名
python main.py | grep -i "Config"

# 仅查看 TypeScript 文件中的类型
python main.py --json | jq '.[] | select(.file | endswith(".ts"))'

# 按种类分组统计
python main.py --json | jq 'group_by(.kind) | map({kind: .[0].kind, count: length})'

# 按文件分组显示
python main.py --group-by-file
```

### 输出格式

- **默认（文本）**: 人类可读的表格格式，完整输出所有结果
- **`--json`**: 机器可读 JSON，每项含 `name`、`kind`、`file`、`line` 四个字段

> 诊断信息（搜索目录、排除目录、结果数量）输出到 stderr，不干扰管道数据流。
