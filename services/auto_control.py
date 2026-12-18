"""
兼容模块：统一复用带计算通道的自动控制运行时，避免双份实现分叉。
"""

from services.auto_control_with_calc import Runtime, get_runtime, start_runtime

__all__ = ["Runtime", "get_runtime", "start_runtime"]
