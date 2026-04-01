"""通知器基类 - 所有自定义通知器须继承此类"""

from abc import ABC, abstractmethod
from typing import List

from rss_framework.models import FeedItem


class BaseNotifier(ABC):
    """通知推送器抽象基类

    自定义通知器只需继承此类并实现 notify() 方法。
    框架会自动发现并注册所有 BaseNotifier 的子类。
    """

    # 通知器名称，用于在配置中引用；子类必须覆盖
    name: str = ""

    def configure(self, config: dict) -> None:
        """接收配置参数，子类可覆盖

        Args:
            config: 通知器专属配置字典
        """

    @abstractmethod
    def notify(self, items: List[FeedItem]) -> bool:
        """推送通知

        Args:
            items: 需要推送的新条目列表

        Returns:
            是否推送成功
        """
        ...

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.name:
            _registry[cls.name] = cls


# 通知器注册表
_registry: dict[str, type["BaseNotifier"]] = {}


def get_notifier(name: str) -> BaseNotifier:
    """根据名称获取通知器实例"""
    if name not in _registry:
        raise ValueError(
            f"未知通知器: {name!r}，可用: {list(_registry.keys())}"
        )
    return _registry[name]()


def list_notifiers() -> list[str]:
    """列出所有已注册的通知器名称"""
    return list(_registry.keys())
