from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts import asset_overview_065 as ov


def _manifest() -> dict:
    def rec(cid, approved, task=None):
        r = {"id": cid, "file": f"assets/candidates/{cid}.png", "approved": approved,
             "purpose": f"purpose {cid}"}
        if task:
            r["task"] = task
        return r

    def sel(name, cand):
        return {"id": name, "file": f"client/images/{name}.png",
                "selected_candidate": f"assets/candidates/{cand}.png", "selection_reason": "r|x"}

    return {
        "images": [rec("ok", True, "010"), rec("pend", False, "060"), rec("pend_nt", False)],
        "selections": [sel("icon_a", "ok"), sel("bg_b", "pend"), sel("enemy_c", "gone"),
                       sel("npc_d", "pend_nt")],
    }


class OverviewTests(unittest.TestCase):
    def test_classify_and_group(self):
        files = [f"client/images/{n}.png" for n in
                 ("icon_a", "bg_b", "enemy_c", "npc_d", "dice_e", "weird_f")]
        items, anomalies = ov.classify(files, _manifest())
        by = {i.name: i for i in items}
        self.assertEqual(by["icon_a"].status, ov.APPROVED)
        self.assertEqual(ov.label_of(by["icon_a"]), "已验收")
        self.assertEqual(ov.label_of(by["bg_b"]), "待验收 · 060")
        self.assertEqual(ov.label_of(by["npc_d"]), "待验收")
        self.assertEqual(by["enemy_c"].status, ov.PENDING)
        self.assertEqual(ov.label_of(by["enemy_c"]), "待验收 · 无候选记录")
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(by["dice_e"].status, ov.NONE)
        self.assertEqual(ov.label_of(by["dice_e"]), "无记录")
        self.assertEqual([by[n].group for n in ("icon_a", "dice_e", "bg_b", "enemy_c", "npc_d", "weird_f")],
                         ["icons", "icons", "backgrounds", "enemies", "characters", "others"])

    def test_pending_order(self):
        mk = lambda n, t: ov.Item(f"{n}.png", n, "icons", ov.PENDING, t)
        order = [i.name for i in ov.sort_pending([mk("b", None), mk("z", "020"), mk("a", "060"), mk("c", "060")])]
        self.assertEqual(order, ["a", "c", "z", "b"])

    def test_pending_sections_and_pages(self):
        font, _ = ov.load_font()
        line_h = 16
        mk = lambda n, g: ov.Item(f"{n}.png", n, g, ov.PENDING)
        items = [mk("icon_x", "icons"), mk("bg_x", "backgrounds"), mk("enemy_x", "enemies")]
        pages = ov.plan_pages(ov.split_groups(items), line_h, True)
        self.assertEqual(len(pages), 1)
        heads = [r[1] for r in pages[0] if r[0] == "head"]
        self.assertEqual(heads, ["icons", "backgrounds", "enemies"])
        self.assertEqual(ov.cell_size("icons", line_h)[0], 112 + 12)
        self.assertEqual(ov.cell_size("backgrounds", line_h)[0], 320 + 12)
        self.assertEqual(ov.cell_size("enemies", line_h)[0], 220 + 12)
        many = [mk(f"icon_{n}", "icons") for n in range(2000)]
        pages = ov.plan_pages(ov.split_groups(many), line_h, True)
        self.assertGreater(len(pages), 1)
        for rows in pages:
            self.assertLessEqual(ov.HEADER_H + sum(r[3] for r in rows) + ov.MARGIN, ov.SHEET_MAX_HEIGHT)
        self.assertEqual(ov.plan_pages([], line_h, False), [])

    def test_long_names_stay_distinct(self):
        from PIL import ImageDraw
        font, _ = ov.load_font()
        draw = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        names = ["icon_cursed_holy_staff", "icon_cursed_holy_sword"] + \
                [f"icon_prism_weapon_{k}" for k in ("cleric", "hero", "mage", "thief")]
        labels = [tuple(ov.wrap_name(draw, n, font, 114)) for n in names]
        self.assertEqual(len(set(labels)), len(names))
        for lines in labels:
            self.assertLessEqual(len(lines), 2)

    def test_build_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "client" / "images"
            img.mkdir(parents=True)
            names = ["icon_a", "bg_b", "enemy_c", "npc_d", "weird_f", "dice_e"]
            for n in names:
                Image.new("RGB", (20, 10), (200, 10, 10)).save(img / f"{n}.png")
            alpha = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            alpha.putpixel((8, 8), (255, 255, 255, 255))
            alpha.save(img / "icon_alpha.png")
            files = [f"client/images/{n}.png" for n in names + ["icon_alpha"]]
            manifest = _manifest()
            manifest["selections"].append(
                {"file": "client/images/missing.png", "selected_candidate": "assets/candidates/ok.png"})
            out = root / "out"
            summary = ov.build(root, out, files, ["client/images/stray.png"], manifest, "abc1234")
            self.assertEqual(summary["total"], 7)
            self.assertIn("others", summary["groups"])
            for name in summary["files"]:
                if name.endswith(".jpg"):
                    with Image.open(out / name) as sheet:
                        self.assertEqual(sheet.width, 1600)
                        self.assertLessEqual(sheet.height, 3600)
            text = (out / "index.md").read_text(encoding="utf-8")
            for section in ("## 汇总", "## 待验收清单", "## 无记录", "## 异常"):
                self.assertIn(section, text)
            self.assertIn("stray.png", text)
            self.assertIn("selections 里的文件在磁盘上不存在", text)
            self.assertIn("pending-1.jpg", summary["files"])


class RealRepoTests(unittest.TestCase):
    def test_invariants(self):
        files = [f for f in ov.git_lines(ov.ROOT, "ls-files", ov.IMAGE_DIR) if ov.is_image(f)]
        if not files:
            self.skipTest("no tracked images")
        manifest = json.loads((ov.ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
        items, _ = ov.classify(files, manifest)
        self.assertEqual(len(items), len(files))
        self.assertEqual(len({i.file for i in items}), len(files))
        for i in items:
            self.assertIn(i.group, ov.GROUPS)
            self.assertIn(i.status, ov.STATUSES)
        self.assertEqual(sum(ov.counts(items)[s] for s in ov.STATUSES), len(files))


if __name__ == "__main__":
    unittest.main()
