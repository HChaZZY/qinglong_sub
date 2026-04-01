# RSS订阅推送框架（青龙面板）

模块化的 RSS 订阅检查 & 更新推送框架，专为青龙面板设计。

## 目录结构

```
multi-sub/
├── rss_framework/
│   ├── core.py             # 核心调度引擎
│   ├── models.py           # 数据模型（FeedItem, FeedSource）
│   ├── storage.py          # 状态持久化（去重记录）
│   ├── parsers/
│   │   ├── base.py         # 解析器基类 + 自动注册
│   │   └── generic.py      # 通用RSS/Atom解析器
│   └── notifiers/
│       ├── base.py         # 通知器基类 + 自动注册
│       ├── console.py      # 控制台输出（调试用）
│       └── ql_notify.py    # 青龙内置通知（Server酱/Bark/TG等）
├── plugins/                # 用户自定义插件目录（可选）
├── config.json             # 订阅源 & 通知配置
├── rss_task.py             # 青龙定时任务入口
└── requirements.txt
```

## 青龙面板部署

### 1. 添加仓库/脚本

在青龙面板「脚本管理」中上传整个 `multi-sub` 目录，或通过订阅仓库拉取。

### 2. 安装依赖

在「依赖管理」→「Python3」中添加：

```
feedparser
```

### 3. 配置订阅源

编辑 `config.json`：

```json
{
  "sources": [
    {
      "name": "源名称",
      "url": "RSS订阅地址",
      "parser": "generic",
      "enabled": true
    }
  ],
  "notifiers": [
    {"name": "console", "config": {}},
    {"name": "qinglong", "config": {"title": "RSS更新"}}
  ]
}
```

### 4. 添加定时任务

- 命令：`task multi-sub/rss_task.py`
- 定时规则：`30 */1 * * *`（每小时执行一次）

### 环境变量（可选）

| 变量名 | 说明 |
|--------|------|
| `RSS_CONFIG_PATH` | 自定义配置文件路径 |
| `RSS_STATE_PATH` | 自定义状态文件路径 |

## 扩展指南

### 自定义解析器

创建 `plugins/my_parser.py`：

```python
from rss_framework.models import FeedItem, FeedSource
from rss_framework.parsers.base import BaseParser

class MyCustomParser(BaseParser):
    name = "my_parser"  # 配置中引用此名称

    def parse(self, source: FeedSource) -> list[FeedItem]:
        # 自定义解析逻辑
        # source.url 是订阅地址
        # source.extra 是配置中的额外参数
        items = []
        # ... 你的解析代码 ...
        return items
```

在 `config.json` 中引用：

```json
{"name": "我的源", "url": "https://...", "parser": "my_parser"}
```

### 自定义通知器

创建 `plugins/my_notifier.py`：

```python
from rss_framework.models import FeedItem
from rss_framework.notifiers.base import BaseNotifier

class MyNotifier(BaseNotifier):
    name = "my_notifier"  # 配置中引用此名称

    def configure(self, config: dict) -> None:
        self.webhook_url = config.get("webhook_url", "")

    def notify(self, items: list[FeedItem]) -> bool:
        # 自定义推送逻辑
        # 返回 True 表示成功
        return True
```

在 `config.json` 中引用：

```json
{"name": "my_notifier", "config": {"webhook_url": "https://..."}}
```

## 设计原则

- **自动注册**：继承 `BaseParser`/`BaseNotifier` 并设置 `name` 即可自动注册，无需手动配置
- **插件热加载**：`plugins/` 目录下的 `.py` 文件会自动加载
- **状态去重**：基于 SHA256 哈希去重，自动清理过期记录（默认30天）
- **原子写入**：状态文件使用 tmp+rename 保证写入安全
- **青龙兼容**：遵循青龙面板日志、通知、环境变量等最佳实践
