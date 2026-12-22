#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
零依赖纯 Python 3 Electron ASAR 读取 / 局部补丁 / 重打包工具。

特点：
1. 完整保留原始文件的目录结构、executable 与 unpacked 标志。
2. 对每个修改过的文件重新计算 Electron ASAR integrity（SHA-256 + 4MB 分块哈希）。
3. 严格按 Electron Chromium Pickle 格式对齐 header 长度（4 字节对齐）。
4. 支持在不全量解包磁盘的情况下，直接对内存中的指定文件做字节级安全替换。
"""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BLOCK_SIZE = 4 * 1024 * 1024  # 4 MiB, matches Electron's default integrity blockSize


def compute_integrity(data: bytes, block_size: int = BLOCK_SIZE) -> dict:
    full_hash = hashlib.sha256(data).hexdigest()
    blocks: List[str] = []
    if not data:
        blocks.append(full_hash)
    else:
        for i in range(0, len(data), block_size):
            blocks.append(hashlib.sha256(data[i : i + block_size]).hexdigest())
    return {
        "algorithm": "SHA256",
        "hash": full_hash,
        "blockSize": block_size,
        "blocks": blocks,
    }


class AsarArchive:
    def __init__(self, header: dict, raw_payload: bytes, entries_index: Dict[str, dict]):
        self.header = header
        self.raw_payload = raw_payload
        self.entries_index = entries_index

    @classmethod
    def open(cls, asar_path: Path) -> "AsarArchive":
        with asar_path.open("rb") as f:
            prefix = f.read(16)
            if len(prefix) != 16:
                raise ValueError(f"无效的 ASAR 文件（头部过短）：{asar_path}")
            u0, header_size, header_obj_size, json_len = struct.unpack("<4I", prefix)
            if u0 != 4:
                raise ValueError(f"不支持的 ASAR pickle 前缀：{u0}")
            if json_len > header_obj_size or header_obj_size > header_size:
                raise ValueError("ASAR 头部长度元数据异常")
            header_bytes = f.read(json_len)
            if len(header_bytes) != json_len:
                raise ValueError("ASAR 头部 JSON 读取不完整")
            header = json.loads(header_bytes.decode("utf-8"))
            data_offset = 8 + header_size
            f.seek(data_offset)
            raw_payload = f.read()

        index: Dict[str, dict] = {}

        def _walk(node: dict, prefix_path: str = "") -> None:
            for name, meta in node.get("files", {}).items():
                rel = f"{prefix_path}/{name}" if prefix_path else name
                if "files" in meta:
                    _walk(meta, rel)
                else:
                    index[rel] = meta

        _walk(header)
        return cls(header=header, raw_payload=raw_payload, entries_index=index)

    def has_file(self, rel_path: str) -> bool:
        return rel_path in self.entries_index

    def read_bytes(self, rel_path: str) -> bytes:
        meta = self.entries_index.get(rel_path)
        if meta is None:
            raise FileNotFoundError(f"ASAR 中不存在文件：{rel_path}")
        if meta.get("unpacked"):
            raise ValueError(f"文件位于 app.asar.unpacked 中，无法直接从 asar 读取：{rel_path}")
        offset = int(meta["offset"])
        size = int(meta["size"])
        return self.raw_payload[offset : offset + size]

    def read_text(self, rel_path: str, encoding: str = "utf-8") -> str:
        return self.read_bytes(rel_path).decode(encoding)

    def write_with_replacements(
        self,
        out_path: Path,
        replacements: Dict[str, bytes],
        recompute_all_integrity: bool = False,
    ) -> None:
        """
        将原始 ASAR 配合 replacements（相对路径 -> 新字节内容）写出为新的 ASAR 文件。
        """
        new_header = json.loads(json.dumps(self.header))
        payload_chunks: List[bytes] = []
        current_offset = 0

        def _rebuild(node: dict, prefix_path: str = "") -> None:
            nonlocal current_offset
            for name, meta in node.get("files", {}).items():
                rel = f"{prefix_path}/{name}" if prefix_path else name
                if "files" in meta:
                    _rebuild(meta, rel)
                    continue
                if meta.get("unpacked"):
                    if rel in replacements:
                        raise ValueError(f"暂不支持直接替换 unpacked 文件：{rel}")
                    continue

                if rel in replacements:
                    data = replacements[rel]
                    meta["size"] = len(data)
                    meta["offset"] = str(current_offset)
                    meta["integrity"] = compute_integrity(data)
                else:
                    old_off = int(meta["offset"])
                    old_size = int(meta["size"])
                    data = self.raw_payload[old_off : old_off + old_size]
                    meta["offset"] = str(current_offset)
                    if recompute_all_integrity or "integrity" in meta:
                        if recompute_all_integrity:
                            meta["integrity"] = compute_integrity(data)

                payload_chunks.append(data)
                current_offset += len(data)

        _rebuild(new_header)

        # 验证所有替换目标都确实存在于 ASAR 中
        missing = [k for k in replacements if k not in self.entries_index]
        if missing:
            raise FileNotFoundError(f"ASAR 中未找到以下待替换文件：{missing}")

        json_bytes = json.dumps(new_header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        json_len = len(json_bytes)
        # 按 4 字节对齐
        pad_len = (4 - (json_len % 4)) % 4
        header_obj_size = 4 + json_len + pad_len
        header_size = 4 + header_obj_size

        header_pickle = struct.pack(
            "<4I",
            4,
            header_size,
            header_obj_size,
            json_len,
        ) + json_bytes + (b"\x00" * pad_len)

        tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with tmp_path.open("wb") as f:
            f.write(header_pickle)
            for chunk in payload_chunks:
                f.write(chunk)
        tmp_path.replace(out_path)


def verify_asar_integrity(asar_path: Path) -> Tuple[bool, Optional[str]]:
    """校验 ASAR 中所有带 integrity 字段的 packed 文件的 SHA-256。"""
    try:
        arc = AsarArchive.open(asar_path)
    except Exception as exc:
        return False, f"读取失败：{exc}"

    for rel, meta in arc.entries_index.items():
        if meta.get("unpacked"):
            continue
        integrity = meta.get("integrity")
        if not integrity:
            continue
        data = arc.read_bytes(rel)
        if len(data) != int(meta["size"]):
            return False, f"文件大小不匹配：{rel}"
        calc = compute_integrity(data, integrity.get("blockSize", BLOCK_SIZE))
        if calc["hash"] != integrity.get("hash") or calc["blocks"] != integrity.get("blocks"):
            return False, f"SHA-256 完整性校验失败：{rel}"
    return True, None


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
