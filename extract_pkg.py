#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_pkg.py — 提取 ShyPetal / Wallpaper Engine 场景包（.pkg / PKGV0024 格式）中的图片与全部资源。

用法：
    python extract_pkg.py <scene.pkg> [输出目录]

示例：
    python extract_pkg.py scene.pkg
    python extract_pkg.py scene.pkg out/

说明：
    .pkg 是自定义归档格式，结构为：
        版本(4B) + 魔数 "PKGV0024"(8B) + 条目数(4B)
        + 若干索引条目：name_len(4B) + name + offset(4B) + size(4B)
        + 数据区（按 size 顺序连续存放）

    其中 .tex 纹理文件是 Wallpaper Engine 的纹理容器，支持三种内嵌图片：
        1. ImageFormat=13  → 内嵌 PNG
        2. ImageFormat=2   → 内嵌 JPEG
        3. ImageFormat=-1  → raw 像素 + LZ4 压缩（需解压后重建图片）

依赖：
    pip install lz4 pillow
"""

import os
import struct
import sys

MAGIC_PREFIX = b"PKGV00"  # 兼容 PKGV0021 / PKGV0024 等版本

# 尝试导入可选依赖
try:
    import lz4.block as _lz4
except ImportError:
    _lz4 = None

try:
    from PIL import Image as _Image
except ImportError:
    _Image = None


def parse_pkg(data: bytes):
    """解析 pkg 头部，返回 [(name, size), ...] 列表与数据区起始偏移。"""
    # 支持 PKGV0021 / PKGV0024 等多个版本（魔数前 6 字节均为 "PKGV00"）
    if len(data) < 16 or data[4:10] != MAGIC_PREFIX:
        raise ValueError("不是有效的 PKG 格式文件（魔数不匹配）")

    count = struct.unpack("<I", data[12:16])[0]

    off = 16
    entries = []
    for _ in range(count):
        name_len = struct.unpack("<I", data[off:off + 4])[0]
        off += 4
        name = data[off:off + name_len].decode("utf-8", "replace")
        off += name_len
        offset = struct.unpack("<I", data[off:off + 4])[0]  # noqa: F841
        off += 4
        size = struct.unpack("<I", data[off:off + 4])[0]
        off += 4
        entries.append((name, size))

    return entries, off  # off 即数据区起始位置


def parse_tex(blob: bytes):
    """
    解析 Wallpaper Engine .tex 纹理容器，返回 (image_format, width, height, mip0_bytes)。

    image_format: 13=PNG, 2=JPEG, -1=raw(需要 LZ4 解压)
    """
    if len(blob) < 46 or blob[:8] != b"TEXV0005":
        return None

    off = 0
    off += 9                       # "TEXV0005\0"
    if blob[off:off + 8] != b"TEXI0001":
        return None
    off += 9                       # "TEXI0001\0"

    # 7 × int32: Format, Flags, TexW, TexH, ImgW, ImgH, Unk
    fmt, flags, tex_w, tex_h, img_w, img_h, unk = struct.unpack(  # noqa: F841
        "<7i", blob[off:off + 28])
    off += 28

    container = blob[off:off + 8]
    if container not in (b"TEXB0001", b"TEXB0002", b"TEXB0003", b"TEXB0004"):
        return None
    off += 9                       # "TEXB000X\0"

    image_count = struct.unpack("<i", blob[off:off + 4])[0]
    off += 4

    image_format = 0
    if container in (b"TEXB0003", b"TEXB0004"):
        image_format = struct.unpack("<i", blob[off:off + 4])[0]
        off += 4
        if container == b"TEXB0004":
            is_video = struct.unpack("<i", blob[off:off + 4])[0]  # noqa: F841
            off += 4

    # 只读第一张 image 的 mip0
    mip_count = struct.unpack("<i", blob[off:off + 4])[0]
    off += 4
    if mip_count <= 0:
        return None

    mip_w, mip_h, is_lz4, dec_bytes, byte_count = struct.unpack(
        "<5i", blob[off:off + 20])
    off += 20
    mip_bytes = blob[off:off + byte_count]

    return image_format, mip_w, mip_h, is_lz4, dec_bytes, mip_bytes


def tex_to_image(tex_data: bytes):
    """
    把 .tex 二进制转成 (PIL.Image, 扩展名)，失败返回 None。

    支持：内嵌 PNG / 内嵌 JPEG / raw + LZ4 压缩（RGBA8888、DXT 等常见格式）。
    """
    info = parse_tex(tex_data)
    if info is None:
        return None
    image_format, w, h, is_lz4, dec_bytes, mip_bytes = info

    # 1) 内嵌 PNG / JPEG：mip 字节就是完整图片文件
    if image_format in (13, 2):
        if _Image is None:
            return None
        import io
        try:
            img = _Image.open(io.BytesIO(mip_bytes))
            img.load()
            return img, (".png" if image_format == 13 else ".jpg")
        except Exception:
            return None

    # 2) raw 格式（image_format == -1）
    if image_format == -1:
        raw = mip_bytes
        if is_lz4:
            if _lz4 is None:
                return None
            try:
                raw = _lz4.decompress(mip_bytes, uncompressed_size=dec_bytes)
            except Exception:
                return None

        if _Image is None:
            return None

        # 仅处理常见的 RGBA8888 / DXT1 / DXT3 / DXT5 / R8 / RG88
        # 注意：这里重新读取 Format 字段（需要重新解析 header）
        fmt = struct.unpack("<i", tex_data[18:22])[0]

        if fmt == 0:          # RGBA8888 裸数据本身就是 RGBA 顺序，不能按 BGRA 解读（否则整体偏蓝）
            img = _Image.frombytes("RGBA", (w, h), raw)
        elif fmt == 7:        # DXT1 (BC1)
            img = _dxt_decode(raw, w, h, 1)
        elif fmt == 6:        # DXT3 (BC2)
            img = _dxt_decode(raw, w, h, 3)
        elif fmt == 4:        # DXT5 (BC3)
            img = _dxt_decode(raw, w, h, 5)
        elif fmt == 8:        # RG88
            img = _Image.frombytes("LA", (w, h), raw)
        elif fmt == 9:        # R8
            img = _Image.frombytes("L", (w, h), raw)
        else:
            return None

        return img, ".png"

    return None


def _dxt_decode(data: bytes, width: int, height: int, dxt_type: int):
    """DXT 解码，返回 RGBA PIL Image。优先用 texture2ddecoder 库，失败则回退到内置实现。"""
    if _Image is None:
        return None

    # 优先使用 texture2ddecoder（速度快、结果准确）
    try:
        import texture2ddecoder as _td
        # texture2ddecoder 输出为 BGRA 字节序，必须按 BGRA 解读，否则红蓝通道互换、画面偏蓝
        if dxt_type == 1:      # DXT1 = BC1
            raw = _td.decode_bc1(data, width, height)
            return _Image.frombytes("RGBA", (width, height), raw, "raw", "BGRA")
        elif dxt_type == 5:    # DXT5 = BC3
            raw = _td.decode_bc3(data, width, height)
            return _Image.frombytes("RGBA", (width, height), raw, "raw", "BGRA")
        # DXT3 (BC2) 库未直接支持，走回退
    except Exception:
        pass

    # 回退：内置纯 Python 解码
    import struct as _s

    block_size = 8 if dxt_type == 1 else 16
    out = bytearray(width * height * 4)

    def color565(c):
        r = (c >> 11) & 0x1F
        g = (c >> 5) & 0x3F
        b = c & 0x1F
        return ((r * 255 + 15) // 31, (g * 255 + 31) // 63, (b * 255 + 15) // 31)

    for by in range(0, height, 4):
        for bx in range(0, width, 4):
            idx = ((by // 4) * (width // 4) + (bx // 4)) * block_size
            if idx + block_size > len(data):
                continue
            c0, c1 = _s.unpack("<HH", data[idx:idx + 4])
            col0 = color565(c0)
            col1 = color565(c1)
            table = data[idx + 4:idx + 8]

            if c0 > c1:
                colors = [col0, col1,
                          ((2 * col0[0] + col1[0]) // 3, (2 * col0[1] + col1[1]) // 3, (2 * col0[2] + col1[2]) // 3),
                          ((col0[0] + 2 * col1[0]) // 3, (col0[1] + 2 * col1[1]) // 3, (col0[2] + 2 * col1[2]) // 3)]
            else:
                colors = [col0, col1,
                          ((col0[0] + col1[0]) // 2, (col0[1] + col1[1]) // 2, (col0[2] + col1[2]) // 2),
                          (0, 0, 0)]

            for py in range(4):
                for px in range(4):
                    px_in_block = py * 4 + px
                    code = (table[px_in_block // 4] >> (2 * (px_in_block % 4))) & 0x3
                    r, g, b = colors[code]

                    if dxt_type == 1:
                        a = 255
                    elif dxt_type == 3:
                        # DXT3：独立 4bit alpha（每像素 4bit，存于 alpha 块前 8 字节）
                        abyte = data[idx + 8 + px_in_block // 2]
                        a = (abyte >> (4 * (px_in_block % 2))) & 0xF
                        a = a * 17
                    else:  # dxt_type == 5
                        # DXT5：插值 alpha（alpha0/alpha1 + 3bit 索引）
                        a0 = data[idx + 8]
                        a1 = data[idx + 9]
                        alpha_idx_bytes = data[idx + 10:idx + 16]
                        ai = (alpha_idx_bytes[px_in_block // 2] >> (4 * (px_in_block % 2))) & 0x7
                        if a0 > a1:
                            alphas = [a0, a1,
                                      (6 * a0 + 1 * a1) // 7,
                                      (5 * a0 + 2 * a1) // 7,
                                      (4 * a0 + 3 * a1) // 7,
                                      (3 * a0 + 4 * a1) // 7,
                                      (2 * a0 + 5 * a1) // 7,
                                      (1 * a0 + 6 * a1) // 7]
                        else:
                            alphas = [a0, a1,
                                      (4 * a0 + 1 * a1) // 5,
                                      (3 * a0 + 2 * a1) // 5,
                                      (2 * a0 + 3 * a1) // 5,
                                      (1 * a0 + 4 * a1) // 5,
                                      0, 255]
                        a = alphas[ai]

                    ox = bx + px
                    oy = by + py
                    if ox < width and oy < height:
                        o = (oy * width + ox) * 4
                        out[o] = r
                        out[o + 1] = g
                        out[o + 2] = b
                        out[o + 3] = a

    return _Image.frombytes("RGBA", (width, height), bytes(out))


def safe_path(name: str) -> str:
    """把包内 '/' 路径转成本地安全路径。"""
    return name.replace("/", os.sep)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    pkg_path = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "extracted"

    if _lz4 is None or _Image is None:
        print("缺少依赖，请先安装：pip install lz4 pillow")
        sys.exit(1)

    with open(pkg_path, "rb") as f:
        data = f.read()

    entries, data_off = parse_pkg(data)

    os.makedirs(out_dir, exist_ok=True)
    # 图片统一整理到 out_dir/图片 目录（平铺，方便查看）
    img_dir = os.path.join(out_dir, "图片")
    os.makedirs(img_dir, exist_ok=True)
    pos = data_off

    img_count = 0
    for name, size in entries:
        blob = data[pos:pos + size]
        pos += size

        # 写出原始资源文件
        dst = os.path.join(out_dir, safe_path(name))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(blob)
        print(f"[提取] {name}  ({size} 字节)")

        # 若为 .tex，尝试转成图片
        if name.lower().endswith(".tex"):
            result = tex_to_image(blob)
            if result is not None:
                img, ext = result
                # 图片统一放入 图片 目录，用原始文件名（去掉路径前缀）
                base = os.path.basename(name)
                img_stem = os.path.splitext(base)[0]
                img_path = os.path.join(img_dir, img_stem + ext)
                # 处理重名（不同目录下同名文件）
                n = 1
                while os.path.exists(img_path):
                    img_path = os.path.join(img_dir, f"{img_stem}_{n}{ext}")
                    n += 1
                img.save(img_path)
                img_count += 1
                print(f"  -> 图片: {os.path.relpath(img_path, out_dir)}  ({img.width}x{img.height})")

    print(f"\n完成：共提取 {len(entries)} 个文件，其中图片 {img_count} 张")
    print(f"图片已统一整理到: {img_dir}")


if __name__ == "__main__":
    main()
