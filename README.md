<div align="center">

# railreg 📖

**铁路规章全文检索 — Regulation search engine for railway workers.**

[![Python versions](https://img.shields.io/badge/python-3.9%2B-blue)]()
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

```bash
pip install railreg
railreg search 信号机显示距离
railreg add 站细.txt      # 添加内部文档
```

</div>

---

## Demo

```
$ railreg search 道岔

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   道岔   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
6 result(s) in 0.00s

  铁路技术管理规程（摘要）  (第四十六条 §1)
    道岔分为单开道岔、 对称道岔、 三开道岔、 交叉渡线等类型。 单开道岔是最基本的道岔形式， 由转辙器、 连接部分和辙叉三部分组成。
  │
  铁路技术管理规程（摘要）  (第四十七条 §1)
    道岔应保持良好状态， 其各部尺寸应符合规定标准。 尖轨与基本轨密贴， 开通位置正确。 道岔应按规定进行定期检查和维修。
  │
  铁路技术管理规程（摘要）  (第四十五条 §1)
    道岔是使机车车辆从一股道转入另一股道的线路连接设备， 在车站上使用极为广泛。
  │
  铁路安全管理条例  (第十二条 §1)
    铁路道岔及该项设施的制造、 维修应当符合国家标准、 行业标准。
  │
  铁路技术管理规程（摘要）  (第六十一条 §1)
    联锁设备应保证进路上道岔、 信号机和区段之间的正确联锁关系。
```

## Why?

铁路职工日常工作离不开查规章——技规、行规、站细、段规。但现状是：
- 翻纸质书（慢）
- 翻PDF（搜起来也费劲）
- 发微信问同事（打扰别人）

**`railreg` 让你在终端一秒搜到想要的条款。** 全文检索、毫秒返回、上下文+高亮。

## Features

- **全文检索** — SQLite FTS5 引擎，毫秒级搜索
- **智能中文分词** — 自动处理 CJK 文本
- **支持自定义文档** — `railreg add 站细.txt` 添加内部规章
- **支持 PDF** — `pip install pypdf` 后直接搜 PDF
- **彩色高亮** — 匹配词红色高亮显示
- **零配置** — 安装即用，自带3份公开法规样本

## Quick start

### Install

```bash
pip install railreg
```

### Search

```bash
railreg search 信号机显示距离
railreg search "闭塞方式 AND 自动"
railreg search 列车 OR 调车
railreg search "安全保护区"
```

### Add custom documents

```bash
# Add a plain text or markdown file
railreg add 车站行车工作细则.txt --title "站细-北京站"

# Add a PDF (requires pypdf)
pip install pypdf
railreg add 行规.pdf --title "行车组织规则"
```

### Manage

```bash
railreg list            # List all loaded documents
railreg remove tg-2024  # Remove a document
railreg stats           # Index statistics
```

## Built-in data

| 名称 | 来源 | 年份 |
|------|------|:----:|
| 中华人民共和国铁路法 | 全国人大常委会 | 2015 |
| 铁路安全管理条例 | 国务院 | 2013 |
| 铁路技术管理规程（摘要） | 国铁集团 | 2024 |

## Python SDK

```python
from railreg import RegIndex

index = RegIndex()

# Search
results = index.search("联锁设备")
for r in results:
    print(f"[{r.title}] {r.section}")
    print(f"  {r.snippet()}")

# Add document
index.add_text("my-station-rules", "站细-北京站",
    "第一条 本站位于京沪线...",
    source="北京站", year="2024")

# List documents
for doc in index.list_docs():
    print(doc["title"], doc["source"])
```

## Data storage

- Index stored at `~/.cache/railreg/index.db` (SQLite)
- One file, no external dependencies
- Delete or recreate at any time

## What railreg does NOT do

- ❌ No data collection from 12306 or railway internal systems
- ❌ No scraping of copyrighted material
- ❌ No login or authentication

Public regulation data comes from government open sources (gov.cn).

## License

MIT
