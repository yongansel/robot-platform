"""平台层（概念目录 platform/ 的 Python 实现）。

注意：包名必须是 ``robot_platform``，不能叫 ``platform``——标准库有同名模块，
一旦在仓库根出现 ``platform/__init__.py``，会 shadow 标准库并让 pytest 插件、
zstandard 等加载失败。
"""

__version__ = "0.1.0"
