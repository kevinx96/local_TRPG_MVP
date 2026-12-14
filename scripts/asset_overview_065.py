"""Spec 065: contact sheets of every in-use image under client/images/, tagged by review status."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
IMAGE_DIR = "client/images"
DEFAULT_OUT = ROOT / ".tmp-test" / "assets-overview"

SHEET_WIDTH = 1600
SHEET_MAX_HEIGHT = 3600
SHEET_MAX_BYTES = 2 * 1024 * 1024
MARGIN = 16
GAP = 8
HEADER_H = 44
FONT_SIZE = 12
CELL_BG = (0x6B, 0x6B, 0x6B)
SHEET_BG = (0x2B, 0x2B, 0x2B)

APPROVED, PENDING, NONE = "approved", "pending", "none"
STATUSES = (APPROVED, PENDING, NONE)
BORDER = {APPROVED: (60, 200, 90), PENDING: (255, 150, 30), NONE: (170, 170, 170)}
STATUS_ZH = {APPROVED: "已验收", PENDING: "待验收", NONE: "无记录"}
STATUS_EN = {APPROVED: "OK", PENDING: "PENDING", NONE: "NO RECORD"}

GROUPS = ("icons", "backgrounds", "enemies", "characters", "others")
PREFIX_GROUP = (
    (("icon_", "dice_"), "icons"),
    (("bg_",), "backgrounds"),
    (("enemy_",), "enemies"),
    (("npc_", "char_", "companion_"), "characters"),
)
FRAMES = {"icons": (112, 112), "backgrounds": (320, 180), "enemies": (220, 280),
          "characters": (220, 280), "others": (220, 280)}
NEW_TASK = "060"
NEW_TASK_BADGE = "12-14"
FONT_CANDIDATES = ("msyh.ttc", "meiryo.ttc", "YuGothM.ttc", "simsun.ttc")
FONT_DIR = Path("C:/Windows/Fonts")


@dataclass
class Item:
    file: str
    name: str
    group: str
    status: str
    task: Optional[str] = None
    detail: str = ""  # extra label text, e.g. "无候选记录"
    purpose: str = ""
    reason: str = ""


def group_of(name: str) -> str:
    for prefixes, group in PREFIX_GROUP:
        if name.startswith(prefixes):
            return group
    return "others"


def classify(files: Sequence[str], manifest: dict) -> Tuple[List[Item], List[str]]:
    """Return one Item per file plus the anomaly lines found while classifying."""
    selections = {s.get("file"): s for s in manifest.get("selections", [])}
    by_file = {r.get("file"): r for r in manifest.get("images", [])}
    anomalies: List[str] = []
    items: List[Item] = []
    for file in files:
        name = Path(file).stem
        item = Item(file=file, name=name, group=group_of(name), status=NONE)
        sel = selections.get(file)
        if sel is not None:
            chosen = sel.get("selected_candidate")
            record = by_file.get(chosen)
            item.reason = str(sel.get("selection_reason") or "")
            if record is None:
                item.status = PENDING
                item.detail = "无候选记录"
                anomalies.append(f"选中的候选在 images 里没有记录：{file} -> {chosen}")
            else:
                item.task = record.get("task") or None
                item.purpose = str(record.get("purpose") or "")
                item.status = APPROVED if record.get("approved") is True else PENDING
        items.append(item)
    return items, anomalies


def label_of(item: Item, ascii_only: bool = False) -> str:
    if ascii_only:
        if item.status == PENDING:
            extra = "NO CANDIDATE" if item.detail else (item.task or "")
            return f"PENDING {extra}".strip()
        return STATUS_EN[item.status]
    if item.status == PENDING:
        extra = item.detail or item.task
        return f"待验收 · {extra}" if extra else "待验收"
    return STATUS_ZH[item.status]


def sort_pending(items: Sequence[Item]) -> List[Item]:
    ordered = sorted(items, key=lambda i: i.name)
    with_task = sorted([i for i in ordered if i.task], key=lambda i: i.task or "", reverse=True)
    return with_task + [i for i in ordered if not i.task]


def counts(items: Sequence[Item]) -> Dict[str, int]:
    result = {"total": len(items)}
    for status in STATUSES:
        result[status] = sum(1 for i in items if i.status == status)
    return result


def cell_size(group: str, line_h: int) -> Tuple[int, int]:
    """Cell for a group: frame, two name lines, one status line."""
    fw, fh = FRAMES[group]
    return fw + 12, fh + 12 + 3 * line_h + 6


def split_groups(items: Sequence[Item]) -> List[Tuple[str, List[Item]]]:
    return [(g, [i for i in items if i.group == g]) for g in GROUPS if any(i.group == g for i in items)]


Row = Tuple[str, str, List[Item], int]  # (kind "head"/"cells", group, items, height)


def plan_pages(sections: Sequence[Tuple[str, List[Item]]], line_h: int, titled: bool) -> List[List[Row]]:
    """Pack section rows into pages no taller than SHEET_MAX_HEIGHT."""
    budget = SHEET_MAX_HEIGHT - HEADER_H - MARGIN
    pages: List[List[Row]] = [[]]
    used = 0
    for group, items in sections:
        cw, ch = cell_size(group, line_h)
        cols = max(1, (SHEET_WIDTH - 2 * MARGIN + GAP) // (cw + GAP))
        head_h = line_h + 10 if titled else 0
        head_pending = titled
        for start in range(0, len(items), cols):
            need = ch + GAP + (head_h if head_pending else 0)
            if used + need > budget and pages[-1]:
                pages.append([])
                used = 0
                need = ch + GAP + (head_h if titled else 0)
                head_pending = titled
            if head_pending:
                pages[-1].append(("head", group, items, head_h))
                used += head_h
                head_pending = False
            pages[-1].append(("cells", group, items[start:start + cols], ch + GAP))
            used += ch + GAP
    return [p for p in pages if p]


def load_font(size: int = FONT_SIZE) -> Tuple[ImageFont.ImageFont, bool]:
    """Return (font, cjk_ok). Falls back to Pillow's default font with English labels."""
    for name in FONT_CANDIDATES:
        path = FONT_DIR / name
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size), True
            except OSError:
                continue
    return ImageFont.load_default(), False


def fit_text(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…"


def wrap_name(draw: ImageDraw.ImageDraw, name: str, font, width: int) -> List[str]:
    """Up to two lines; break after an underscore, else keep head and tail around an ellipsis."""
    def fits(t: str) -> bool:
        return draw.textlength(t, font=font) <= width

    if fits(name):
        return [name]
    cut = 0
    for i, ch in enumerate(name):
        if ch == "_" and fits(name[:i + 1]):
            cut = i + 1
    if cut == 0:
        cut = max(1, max(i for i in range(1, len(name)) if fits(name[:i])))
    first, rest = name[:cut], name[cut:]
    if fits(rest):
        return [first, rest]
    head = rest[:3]
    tail = ""
    for k in range(1, len(rest) - len(head) + 1):
        if not fits(head + "…" + rest[-k:]):
            break
        tail = rest[-k:]
    head_part = head
    return [first, head_part + "…" + tail]



def draw_cell(sheet: Image.Image, draw: ImageDraw.ImageDraw, item: Item, root: Path,
              x: int, y: int, cw: int, ch: int, font, cjk_ok: bool, line_h: int) -> None:
    color = BORDER[item.status]
    draw.rectangle([x, y, x + cw - 1, y + ch - 1], fill=CELL_BG, outline=color, width=3)
    fw, fh = FRAMES[item.group]
    ox, oy = x + (cw - fw) // 2, y + 6
    try:
        with Image.open(root / item.file) as src:
            image = src.convert("RGBA")
        scale = min(fw / image.width, fh / image.height, 1.0)
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        if size != image.size:
            image = image.resize(size, Image.LANCZOS)
        tx, ty = ox + (fw - size[0]) // 2, oy + (fh - size[1]) // 2
        sheet.paste(image.convert("RGB"), (tx, ty), image.getchannel("A"))
    except OSError:
        draw.text((ox + 4, oy + 4), "?", font=font, fill=(255, 80, 80))
    if item.task == NEW_TASK:
        bw = int(draw.textlength(NEW_TASK_BADGE, font=font)) + 8
        draw.rectangle([ox, oy, ox + bw, oy + line_h], fill=(255, 150, 30))
        draw.text((ox + 4, oy), NEW_TASK_BADGE, font=font, fill=(20, 20, 20))
    text_w = cw - 10
    ty = y + 6 + fh + 4
    lines = wrap_name(draw, item.name, font, text_w)
    for n, line in enumerate(lines):
        draw.text((x + 5, ty + n * line_h), line, font=font, fill=(255, 255, 255))
    draw.text((x + 5, ty + 2 * line_h), fit_text(draw, label_of(item, not cjk_ok), font, text_w),
              font=font, fill=color if item.status != NONE else (235, 235, 235))


def render_sheets(name: str, items: Sequence[Item], root: Path, out: Path, stamp: str,
                  font, cjk_ok: bool, titled: bool = False) -> List[Path]:
    ascent, descent = font.getmetrics() if hasattr(font, "getmetrics") else (FONT_SIZE, 3)
    line_h = ascent + descent + 2
    pages = plan_pages(split_groups(items), line_h, titled)
    c = counts(items)
    title_font = ImageFont.truetype(font.path, 18) if cjk_ok else font
    written: List[Path] = []
    for page, rows in enumerate(pages):
        height = HEADER_H + sum(r[3] for r in rows) + MARGIN
        sheet = Image.new("RGB", (SHEET_WIDTH, height), SHEET_BG)
        draw = ImageDraw.Draw(sheet)
        if cjk_ok:
            title = (f"{name} · 第{page + 1}/{len(pages)}页 · 共{c['total']} · 已验收{c[APPROVED]} / "
                     f"待验收{c[PENDING]} / 无记录{c[NONE]} · {stamp}")
        else:
            title = (f"{name} p{page + 1}/{len(pages)} total {c['total']} OK {c[APPROVED]} / "
                     f"PENDING {c[PENDING]} / NO RECORD {c[NONE]} {stamp}")
        draw.text((MARGIN, 12), title, font=title_font, fill=(255, 255, 255))
        y = HEADER_H
        for kind, group, row_items, row_h in rows:
            if kind == "head":
                text = (f"{group}（{len(row_items)}）" if cjk_ok else f"{group} ({len(row_items)})")
                draw.text((MARGIN, y + 2), text, font=font, fill=(255, 210, 120))
            else:
                cw, ch = cell_size(group, line_h)
                for n, item in enumerate(row_items):
                    draw_cell(sheet, draw, item, root, MARGIN + n * (cw + GAP), y, cw, ch,
                              font, cjk_ok, line_h)
            y += row_h
        path = out / f"{name}-{page + 1}.jpg"
        save_jpeg(sheet, path)
        written.append(path)
    return written


def save_jpeg(sheet: Image.Image, path: Path) -> None:
    for quality in (90, 82, 74, 66, 58):
        sheet.save(path, "JPEG", quality=quality)
        if path.stat().st_size <= SHEET_MAX_BYTES:
            return


def md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def write_index(out: Path, items: Sequence[Item], by_group: Dict[str, List[Item]],
                anomalies: Sequence[str], stamp: str, cjk_ok: bool) -> Path:
    lines = ["# 在用素材总览", "", f"生成：{stamp}", ""]
    if not cjk_ok:
        lines += ["注意：没有找到中日文字体，总览图标签退回英文（OK / PENDING / NO RECORD）。", ""]
    lines += ["## 汇总", "", "| 组 | 总数 | 已验收 | 待验收 | 无记录 |", "|---|---|---|---|---|"]
    for group in GROUPS:
        if group in by_group:
            c = counts(by_group[group])
            lines.append(f"| {group} | {c['total']} | {c[APPROVED]} | {c[PENDING]} | {c[NONE]} |")
    c = counts(items)
    lines.append(f"| 合计 | {c['total']} | {c[APPROVED]} | {c[PENDING]} | {c[NONE]} |")
    lines += ["", "## 待验收清单", ""]
    pending = sort_pending([i for i in items if i.status == PENDING])
    if pending:
        lines += ["| 文件 | task | 用途 | 选择理由 |", "|---|---|---|---|"]
        for i in pending:
            reason = i.reason if len(i.reason) <= 60 else i.reason[:60] + "…"
            lines.append(f"| {md_cell(i.file)} | {md_cell(i.task or '-')} | "
                         f"{md_cell(i.purpose)} | {md_cell(reason)} |")
    else:
        lines.append("无")
    lines += ["", "## 无记录", ""]
    any_none = False
    for group in GROUPS:
        names = sorted(i.name for i in by_group.get(group, []) if i.status == NONE)
        if names:
            any_none = True
            lines.append(f"- {group}（{len(names)}）：" + "、".join(names))
    if not any_none:
        lines.append("无")
    lines += ["", "## 异常", ""]
    lines += [f"- {a}" for a in anomalies] if anomalies else ["无"]
    path = out / "index.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def git_lines(root: Path, *args: str) -> List[str]:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                            encoding="utf-8", check=False)
    return [line for line in result.stdout.splitlines() if line.strip()]


def is_image(path: str) -> bool:
    return Path(path).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def build(root: Path, out: Path, files: Sequence[str], untracked: Sequence[str],
          manifest: dict, commit: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    font, cjk_ok = load_font()
    stamp = f"{date.today().isoformat()} {commit}"
    files = sorted(files)
    items, anomalies = classify(files, manifest)
    for sel in manifest.get("selections", []):
        file = sel.get("file")
        if file and not (root / file).exists():
            anomalies.append(f"selections 里的文件在磁盘上不存在：{file}")
    anomalies += [f"client/images/ 下的文件没被 git 跟踪：{f}" for f in sorted(untracked)]
    by_group: Dict[str, List[Item]] = {g: [] for g in GROUPS}
    for item in items:
        by_group[item.group].append(item)
    by_group = {g: v for g, v in by_group.items() if v}
    written: List[Path] = []
    for group, group_items in by_group.items():
        written += render_sheets(group, group_items, root, out, stamp, font, cjk_ok)
    pending = sort_pending([i for i in items if i.status == PENDING])
    if pending:
        written += render_sheets("pending", pending, root, out, stamp, font, cjk_ok, titled=True)
    index = write_index(out, items, by_group, anomalies, stamp, cjk_ok)
    return {
        "total": len(items),
        "groups": {g: counts(v) for g, v in by_group.items()},
        "pending_sheet": len(pending),
        "cjk_font": cjk_ok,
        "anomalies": len(anomalies),
        "files": [p.name for p in written] + [index.name],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    manifest = json.loads((ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
    tracked = [f for f in git_lines(ROOT, "ls-files", IMAGE_DIR) if is_image(f)]
    untracked = [f for f in git_lines(ROOT, "ls-files", "--others", "--exclude-standard", IMAGE_DIR)
                 if is_image(f)]
    commit = (git_lines(ROOT, "rev-parse", "--short", "HEAD") or ["unknown"])[0]
    summary = build(ROOT, args.out, tracked, untracked, manifest, commit)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
