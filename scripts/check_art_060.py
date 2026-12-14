from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TASK = "060"
BATCH = f"assets/candidates/{TASK}"
ICON_IDS = (
    "icon_antidote_herb",
    "icon_burn_salve",
    "icon_smelling_salts",
    "icon_panacea",
    "icon_blinding_powder",
    "icon_oil_flask",
    "icon_haze_ball",
    "icon_purifying_bell",
    "icon_trap_probe",
    "icon_hero_holy_sword",
    "icon_spellbook_lightning",
    "icon_spellbook_arcane_lance",
)
PORTRAIT_ID = "npc_oaksdawn_priest"
EXPECTED = {
    f"{BATCH}/{asset_id}/candidate_{number:02d}.png": asset_id
    for asset_id in (*ICON_IDS, PORTRAIT_ID)
    for number in range(1, 7 if asset_id == PORTRAIT_ID else 3)
}
QA_FILES = {"prompts": f"{BATCH}/generation.json", "sheet": f"{BATCH}/contact_sheet.png"}
# 060b: design lead picks (2026-12-14), installed byte for byte into client/images/.
PICKS = {
    "icon_antidote_herb": 1, "icon_burn_salve": 1, "icon_smelling_salts": 2, "icon_panacea": 1,
    "icon_blinding_powder": 1, "icon_oil_flask": 2, "icon_haze_ball": 1, "icon_purifying_bell": 1,
    "icon_trap_probe": 1, "icon_hero_holy_sword": 1, "icon_spellbook_lightning": 1,
    "icon_spellbook_arcane_lance": 2, PORTRAIT_ID: 5,
}
INSTALLED = {f"client/images/{asset_id}.png": f"{BATCH}/{asset_id}/candidate_{number:02d}.png"
             for asset_id, number in PICKS.items()}
ICON_LIMIT = 22_000


def inspect_image(path: Path, portrait: bool) -> tuple[bool, str]:
    with path.open("rb") as file:
        header = file.read(26)
        file.seek(0)
        with Image.open(file) as image:
            size = image.size
            if (
                header[:8] != b"\x89PNG\r\n\x1a\n"
                or header[12:16] != b"IHDR"
                or header[24:26] != bytes((8, 6))
                or image.mode != "RGBA"
                or size != ((1024, 1536) if portrait else (128, 128))
            ):
                return False, f"规格不符 {image.format} {image.mode} {size}"
            alpha = image.getchannel("A")

    width, height = size
    corner_positions = ((0, 0), (0, height - 1), (width - 1, 0), (width - 1, height - 1))
    corners = tuple(alpha.getpixel(position) for position in corner_positions)
    histogram = alpha.histogram()
    area = width * height
    opaque = histogram[255] / area
    ok = corners == (0, 0, 0, 0)
    summary = f"{width}×{height} RGBA8 角α={corners} 不透明={opaque:.2%}"
    if portrait:
        translucent = sum(histogram[8:248]) / area
        bounds = alpha.getbbox()
        margin = min(bounds[0], bounds[1], width - bounds[2], height - bounds[3]) if bounds else 0
        return ok and 0.15 <= opaque <= 0.60 and translucent < 0.08 and margin >= 16, (
            f"{summary} 半透明={translucent:.2%} 最窄边距={margin}px"
        )

    interior = alpha.crop((8, 8, width - 8, height - 8))
    band = (histogram[255] - interior.histogram()[255]) / (area - interior.width * interior.height)
    length = path.stat().st_size
    return ok and 0.05 <= opaque <= 0.70 and band < 0.02 and length <= ICON_LIMIT, (
        f"{summary} 外圈8px不透明={band:.2%} {length}B"
    )


def read_json(path: str):
    with (ROOT / path).open(encoding="utf-8") as file:
        return json.load(file)


def valid_manifest_entry(entry: dict, asset_id: str) -> bool:
    try:
        date.fromisoformat(entry["generation_date"])
    except (KeyError, TypeError, ValueError):
        return False
    refs = entry.get("reference_images")
    prompt = entry.get("prompt")
    use_case = "illustration-story" if asset_id == PORTRAIT_ID else "stylized-concept"
    prompt_prefixes = (f"Use case: {use_case}.",)
    if asset_id == PORTRAIT_ID:
        prompt_prefixes += ("Original full-body visual novel sprite,",)
    return (
        entry.get("id") == asset_id
        and entry.get("generator") == "image_gen"
        and entry.get("approved") is False
        and isinstance(prompt, str)
        and prompt.startswith(prompt_prefixes)
        and isinstance(refs, list)
        and all(isinstance(ref, str) and (ROOT / ref).is_file() for ref in refs)
        and entry.get("use_case") == use_case
        and (ROOT / entry["file"]).is_file()
    )


def inspect_manifest() -> list[tuple[bool, str]]:
    try:
        manifest = read_json("assets/manifest.json")
        task_images = [entry for entry in manifest["images"] if entry.get("task") == TASK]
        images = [entry for entry in task_images if str(entry.get("file", "")).startswith(f"{BATCH}/")]
        installed = {entry.get("file"): entry for entry in task_images if entry not in images}
        entries = {entry.get("file"): entry for entry in images}
        installed_ok = set(installed) == set(INSTALLED) and all(
            entry.get("approved") is False
            and entry.get("source_candidate") == INSTALLED[file]
            and entry.get("prompt") == entries[INSTALLED[file]].get("prompt")
            for file, entry in installed.items()
        )
        selections = [item for item in manifest["selections"] if item.get("task") == TASK]
        selections_ok = len(selections) == len(PICKS) and all(
            item.get("approved") is False
            and INSTALLED.get(item.get("file")) == item.get("selected_candidate")
            and item.get("id") == Path(item["file"]).stem
            and item.get("selected_candidate") in item.get("candidates", [])
            for item in selections
        )
        valid = sum(
            valid_manifest_entry(entries[path], asset_id)
            for path, asset_id in EXPECTED.items()
            if path in entries
        )
        batch = manifest["batches"][TASK]
        qa = batch["qa"]
        date.fromisoformat(batch["generation_date"])
        batch_ok = (
            batch.get("task") == TASK
            and batch.get("generator") == "image_gen"
            and batch.get("approved") is False
            and batch.get("candidate_count") == len(EXPECTED)
            and batch.get("icon_count") == len(ICON_IDS)
            and batch.get("preview_count") == len(EXPECTED)
            and all(qa.get(key) == path and (ROOT / path).is_file() for key, path in QA_FILES.items())
            and isinstance(qa.get("notes"), str)
            and bool(qa["notes"].strip())
        )
        return [
            (True, "manifest JSON（UTF-8 无 BOM）"),
            (valid == len(EXPECTED) == len(images), f"manifest 候选登记 {valid}/{len(EXPECTED)}，批次条目 {len(images)}"),
            (batch_ok, "manifest 批次 060 元数据与 QA 文件"),
            (manifest["tasks"].count(TASK) == 1, "manifest tasks 恰含一条 060"),
            (installed_ok, f"manifest 已安装条目 {len(installed)}/{len(INSTALLED)}（approved=false，来源与提示词对应选中候选）"),
            (selections_ok, f"manifest 060 选图记录 {len(selections)}/{len(PICKS)}（approved=false）"),
            (read_json(QA_FILES["prompts"]) == images, "generation.json 与 manifest 候选一致"),
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return [(False, f"manifest 或 prompts 登记无法核对：{error}")]


def inspect_client_images() -> tuple[bool, str]:
    tree = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", "-z", "HEAD", "--", "client/images/"], cwd=ROOT
    )
    tracked = tree.decode("utf-8").split("\0")
    files = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "client/images").rglob("*")
        if path.is_file()
    }
    added = sorted(files.difference(tracked).difference(INSTALLED))
    identical = sum((ROOT / target).is_file() and (ROOT / target).read_bytes() == (ROOT / source).read_bytes()
                    for target, source in INSTALLED.items())
    return not added and identical == len(INSTALLED), (
        f"client/images 选中素材与候选逐字节一致 {identical}/{len(INSTALLED)}；选图以外新增 {len(added)} 个文件"
        + (f"：{', '.join(added)}" if added else ""))


def main() -> int:
    found = {path.relative_to(ROOT).as_posix() for path in (ROOT / BATCH).glob("*/candidate_*.png")}
    present = len(found.intersection(EXPECTED))
    extra = len(found.difference(EXPECTED))
    checks = [(found == EXPECTED.keys(), f"候选文件 {present}/{len(EXPECTED)}，额外 {extra}")]
    icon_sizes = {asset_id: [] for asset_id in ICON_IDS}
    for file, asset_id in EXPECTED.items():
        try:
            ok, detail = inspect_image(ROOT / file, asset_id == PORTRAIT_ID)
            if asset_id in icon_sizes:
                icon_sizes[asset_id].append((ROOT / file).stat().st_size)
        except OSError as error:
            ok, detail = False, str(error)
        checks.append((ok, f"{asset_id}/{Path(file).name} {detail}"))

    if all(len(sizes) == 2 for sizes in icon_sizes.values()):
        maximum = sum(map(max, icon_sizes.values()))
        checks.append((maximum <= 270_000, f"图标每组任选一张的总大小上界 {maximum}B / 270000B"))
    else:
        checks.append((False, "图标候选不齐，无法计算每组任选一张的总大小上界"))

    checks.extend(inspect_manifest())
    try:
        checks.append(inspect_client_images())
    except (OSError, subprocess.CalledProcessError) as error:
        checks.append((False, f"client/images 无法与 HEAD 对照：{error}"))

    for ok, detail in checks:
        print(f"[{'通过' if ok else '不通过'}] {detail}")
    print(f"汇总：{sum(ok for ok, _ in checks)}/{len(checks)} 项检查符合规格")
    return int(not all(ok for ok, _ in checks))


if __name__ == "__main__":
    raise SystemExit(main())
