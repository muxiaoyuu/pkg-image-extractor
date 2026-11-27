# PKG Image Extractor

从 Wallpaper Engine / ShyPetal 场景包（`.pkg`）中一键提取图片与全部资源的工具。

A one-click tool to extract images and all resources from Wallpaper Engine / ShyPetal scene packages (`.pkg`).

把 `scene.pkg`、`extract_pkg.py`、`一键提取pkg.bat` 放在同一个文件夹，双击 `.bat` 即可完成提取，无需手动配置 Python 环境。

## 功能特性

- **多版本兼容**：解析 `PKGV0017` / `PKGV0018` / `PKGV0021` / `PKGV0024` 等版本（校验前缀 `PKGV00`）
- **完整解包**：还原包内所有原始资源的目录结构（`materials/`、`models/` 等）
- **图片集中整理**：识别出的图片统一放入 `out/图片/`，平铺便于浏览
- **多种纹理格式**：支持 PNG、JPEG、DXT1/3/5、RGBA8888 等
- **颜色校正**：针对 DXT（BGRA）与 RGBA8888（RGBA）分别处理通道顺序，避免画面偏蓝
- **自动依赖安装**：适配多 Python 环境，一键脚本在当前解释器内安装依赖

## 工作原理

`.pkg` 是自定义归档格式：

```
版本(4B) + 魔数"PKGV00xx"(8B) + 条目数(4B)
+ 索引区：name_len(4B) + name + offset(4B) + size(4B)
+ 数据区：按索引顺序连续存放的资源字节
```

其中 `.tex` 是 Wallpaper Engine 纹理容器，内部图片有三种形式：

| imageFormat | 说明 | 处理方式 |
| --- | --- | --- |
| `13` | 内嵌 PNG | 直接导出 |
| `2` | 内嵌 JPEG | 直接导出 |
| `-1` | 裸像素 + LZ4 压缩 | 解压后按纹理格式重建 |

纹理像素格式通过 `.tex` 头部的 Format 字段识别：`0=RGBA8888`、`4=DXT5`、`6=DXT3`、`7=DXT1`、`8=RG88`、`9=R8`。

## 使用方法

### 方式一：一键批处理（推荐，Windows）

1. 把 `scene.pkg`、`extract_pkg.py`、`一键提取pkg.bat` 放到同一文件夹
2. 双击 `一键提取pkg.bat`
3. 脚本自动检测 Python、安装依赖并完成提取
4. 结果在 `out/图片/` 文件夹

> 注意：`.bat` 文件为 CRLF 换行 + 纯 ASCII 编码。如需编辑，请用记事本或支持 CRLF 的编辑器保存；改成 LF 会导致 CMD 将命令拆解报错。

### 方式二：命令行

```bash
pip install lz4 pillow texture2ddecoder
python extract_pkg.py scene.pkg out
```

参数：

- 第一个参数：`scene.pkg` 路径
- 第二个参数：输出目录（默认 `extracted`）

## 依赖

| 库 | 用途 |
| --- | --- |
| `lz4` | LZ4 压缩数据解压 |
| `pillow` | 图片构建与保存 |
| `texture2ddecoder` | DXT/BC 纹理解码（缺失时回退到内置纯 Python 解码） |

要求 Python 3.x。

## 输出结构

```
out/
├── 图片/            # 所有提取出的图片（平铺，统一整理）
│   ├── xxx.png
│   └── ...
├── materials/       # 原始资源（按包内路径还原）
├── models/
└── scene.json
```

## 常见问题

**Q: 提示缺少依赖？**
A: 用一键 `.bat` 会自动安装。手动运行则执行 `pip install lz4 pillow texture2ddecoder`。

**Q: 换了 Python 环境后报错？**
A: 多 Python 环境容易导致依赖装到别的解释器里。`.bat` 会在当前调用的 Python 环境内安装，避免此问题。

**Q: 图片颜色偏蓝？**
A: DXT 系列由 `texture2ddecoder` 解码（输出 BGRA），已按 BGRA 解读；RGBA8888 裸像素本身为 RGBA，按 RGBA 解读。两条路径均已校正。

**Q: 某些图片编号缺失（如缺 4、6）？**
A: 源 `.pkg` 包本身就不含这些编号的资源，属于素材包本身如此，不是提取遗漏。

**Q: 双击 `.bat` 报一堆"不是内部或外部命令"？**
A: `.bat` 文件被保存成了 LF 换行。请用记事本重新保存为 ANSI/GBK 编码、CRLF 换行，或直接用仓库里的原始文件。
