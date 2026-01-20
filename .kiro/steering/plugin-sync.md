# 插件代码同步规范

## 代码同步要求

修复根目录下的代码文件后，必须同步到 `plugin/` 程序打包目录：

- 根目录的 `.py` 文件修复后，同步复制到 `plugin/` 目录
- 保持文件名和代码内容完全一致
- 确保 `plugin/` 目录始终包含最新的可发布版本

## 依赖管理规范

更新 `plugin/requirements.txt` 时：

- **仅包含运行时依赖**：只添加插件运行必需的第三方库
- **排除开发依赖**：不包含 `pytest`、`hypothesis`、`pytest-asyncio` 等测试框架
- **排除标准库**：不包含 Python 内置模块
- 保持依赖版本明确，避免兼容性问题

### 示例

**正确的 plugin/requirements.txt：**
```
aiohttp>=3.8.0
pydantic>=2.0.0
```

**错误的 plugin/requirements.txt：**
```
pytest
hypothesis
pytest-asyncio
```
