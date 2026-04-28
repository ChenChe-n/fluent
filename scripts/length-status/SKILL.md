---
name: length-status
description: 检查项目中所有文本文件的行数，标记超过阈值的文件。输出完整数据，配合管道筛选。默认阈值 200 行。
---

# 代码长度状态工具

检查项目中所有文本文件的行数，标记超过阈值的文件。用于配合项目规范中的单文件行数限制进行自检。

## 统计规则

- 统计文件总行数，包含注释和空行
- 仅统计文本文件（根据扩展名识别），跳过二进制文件
- 默认阈值 200 行，可通过配置或命令行参数调整

## 配置

通过 `config.json` 配置：
- `exclude_dirs`: 排除的目录列表
- `threshold`: 行数阈值，默认 200

## 用法

```bash
# 检查当前目录
python main.py

# 指定目录和阈值
python main.py src/ --threshold 150

# 仅显示超标文件
python main.py --fail-only

# 按行数降序排列
python main.py --sort-by-lines
```

## 输出完整数据 + 管道筛选

工具默认输出**所有文件的完整检查结果**，不做截断。需要筛选时，通过 Unix 管道配合标准工具即可。

### 管道示例

```bash
# 输出 JSON 格式，配合 jq 筛选超标文件
python main.py --json | jq '.[] | select(.status == "FAIL")'

# 找出超过 300 行的文件
python main.py --json | jq '.[] | select(.lines > 300)'

# 仅查看 Python 文件的长度
python main.py --json | jq '.[] | select(.file | endswith(".py"))'

# 按行数降序取前 10 个文件
python main.py --json | jq 'sort_by(-.lines) | .[:10]'

# 统计超标文件数量
python main.py --json | jq '[.[] | select(.status == "FAIL")] | length'

# 只显示文件名和行数（简洁格式）
python main.py --json | jq -r '.[] | "\(.lines)\t\(.file)"' | sort -rn
```

### 输出格式

- **默认（文本）**: 人类可读的表格格式，含 ✅/❌ 标记和汇总信息
- **`--json`**: 机器可读 JSON，每项含 `file`、`lines`、`status` 三个字段

> 诊断信息（检查目录、阈值、排除目录、汇总）输出到 stderr，不干扰管道数据流。
