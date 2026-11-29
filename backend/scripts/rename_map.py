"""Áp dụng bản đồ đổi tên {tên_cũ -> tên_mới} lên văn bản (hàm thuần, không I/O)."""

from __future__ import annotations

import re
from typing import Mapping


def apply_renames(text: str, rename_map: Mapping[str, str]) -> str:
    """Thay mọi tên cũ bằng tên mới trong một lượt; tên cũ dài hơn được ưu tiên để tránh khớp chồng."""
    olds = sorted((o for o in rename_map if o), key=len, reverse=True)
    if not olds:
        return text
    rx = re.compile("|".join(re.escape(o) for o in olds))
    return rx.sub(lambda m: rename_map[m.group(0)], text)
