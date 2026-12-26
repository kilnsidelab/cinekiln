"""Materialize the reusable part of a CLI request without hidden session state."""

import os
import re

from .direct import parse
from .source import ONE, CUT


def effective_sheet(text, args):
    """Fold temporary options into the scene before checking, so the saved plan replays."""
    fields, errors = parse(text)
    if errors:
        raise ValueError(" ".join(errors))
    restrictions = fields.get("限制", "")
    if args.one_take and not ONE.search(restrictions):
        restrictions += ("。" if restrictions and not restrictions.endswith("。") else "") + "一镜到底。"
    if args.require_cut and not CUT.search(restrictions):
        restrictions += ("。" if restrictions and not restrictions.endswith("。") else "") + "必须切镜。"
    if restrictions:
        fields["限制"] = restrictions
    for label, methods in (("必用", args.use), ("禁用", args.avoid)):
        if methods:
            if any("\n" in name or "\r" in name for name in methods):
                raise ValueError("方法 ID 不能包含换行。")
            old = fields.get(label, "")
            ids = re.split(r"[,，\s]+", old)
            added = [m for m in dict.fromkeys(methods) if m and m not in ids]
            fields[label] = "，".join(filter(None, [old, *added]))
    sheet = "".join(f"{k}：{v}\n" for k, v in fields.items())
    if parse(sheet) != (fields, []):
        raise ValueError("场景单无法无损保存。请检查字段与换行。")
    return sheet


def save_new(path, text):
    if path == "-":
        raise ValueError("请指定仓库外的新场景单文件名。")
    try:
        with open(path, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            f.write(text.rstrip() + "\n")
    except FileExistsError:
        raise FileExistsError("场景单已存在，未覆盖。请使用新的版本文件名。") from None
