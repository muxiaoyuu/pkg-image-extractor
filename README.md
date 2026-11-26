# PKG 图片提取工具

从 Wallpaper Engine / ShyPetal 场景包（`.pkg`）中批量提取图片和全部资源的一键工具。

把 `scene.pkg`、`extract_pkg.py`、`一键提取pkg.bat` 放在同一个文件夹，双击 `.bat` 即可完成提取，无需手动配置环境。

## 功能

- 解析多种 PKGV 版本：`PKGV0017` / `PKGV0018` / `PKGV0021` / `PKGV0024` 等（校验前缀 `PKGV00`）
- 解包所有原始资源，并按包内路径还原目录结构
- 将识别出的图片统一整理到 `out/图片/` 文件夹，方便查看
- 支持纹理内部多帧动画，取第一帧（主图）导出
- 自动安装所需依赖，适配多 Python 环境

## 支持的纹理格式

| 容器内嵌格式 | 说明 |
| --- | --- |
| PNG（imageFormat=13） | 直接导出 PNG |
| JPEG（imageFormat=2） | 直接导出 JPG |
| 裸像素 + LZ4（imageFormat=-1） | 支持 RGBA8888、DXT1、DXT3、DXT5、RG88、R8 |

颜色处理说明：DXT 系列交由 `texture2ddecoder` 解码（其输出为 BGRA，已按 BGRA 正确解读）；RGBA8888 裸像素本身为 RGBA，按 RGBA 解读。两种路径均已校正，避免画面偏蓝。

## 使用方法

### 方式一：一键批处理（推荐，Windows）

1. 把 `scene.pkg`、`extract_pkg.py`、`一键提取pkg.bat` 放到同一文件夹
2. 双击 `一键提取pkg.bat`
3. 脚本会自动检测 Python、安装依赖并完成提取
4. 结果在 `out/图片/` 文件夹

> 注意：`.bat` 文件为 CRLF 换行 + 纯 ASCII 编码。如需编辑，请用记事本或支持 CRLF 的编辑器保存，改成 LF 会导致命令被错误拆解。

### 方式二：命令行

```bash
pip install lz4 pillow texture2ddecoder
python extract_pkg.py scene.pkg out
```

参数说明：

- 第一个参数：`scene.pkg` 路径
- 第二个参数：输出目录（默认 `extracted`）

## 依赖

- Python 3.x
- `lz4` —— LZ4 解压
- `pillow` —— 图片构建与保存
- `texture2ddecoder` —— DXT/BC 纹理解码（缺失时回退到内置纯 Python 解码）

## 输出结构

```
out/
├── 图片/            # 所有提取出的图片（平铺，统一整理）
│   ├── xxx.png
│   └── ...
├── materials/       # 原始资源（按包内路径还原）
├── models/
└── ...
```

## 常见问题

**Q: 提示缺少依赖？**
A: 用一键 `.bat` 会自动安装。手动运行则执行 `pip install lz4 pillow texture2ddecoder`。

**Q: 换了 Python 环境后报错？**
A: 多 Python 环境容易导致依赖装到别的解释器里。`.bat` 会在当前调用的 Python 环境内安装，避免此问题。

**Q: 图片颜色不对/偏蓝？**
A: 已针对 DXT（BGRA）和 RGBA8888（RGBA）分别校正通道顺序。

**Q: 某些图片编号缺失（如缺 4、6）？**
A: 源 `.pkg` 包本身就不含这些编号的资源，属于素材包本身如此，不是提取遗漏。
