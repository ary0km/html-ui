#!/usr/bin/env python3
"""规则检查器测试：python3 tests/run_tests.py
每个用例声明期望不通过的规则编号；期望为空表示所有自动检查都应通过（可含需人工确认）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import check  # noqa: E402

CASES = [
    # (文件, 期望不通过的规则编号, 期望退出码)
    ("cases/pass_baseline.html", [], 0),
    ("../template.html", [], 0),
    ("cases/bad_high_sat_red.html", [2], 1),
    ("cases/bad_named_green.html", [2], 1),
    ("cases/bad_many_colors.html", [2], 1),
    ("cases/bad_sans_dark.html", [1], 1),
    ("cases/bad_clutter.html", [3], 1),
    ("cases/bad_long_title.html", [4], 1),
    ("cases/bad_no_header.html", [4], 1),
    ("cases/bad_notes_not_bottom.html", [5], 1),
]


def main():
    ok_all = True
    for rel, expect_fail, expect_code in CASES:
        path = os.path.normpath(os.path.join(HERE, rel))
        out = check.check(path)
        failed = sorted(r["编号"] for r in out["规则"] if r["结果"] == check.FAIL)
        code = 1 if failed else 0
        good = failed == sorted(expect_fail) and code == expect_code
        ok_all &= good
        status = "，".join("规则%d %s" % (r["编号"], r["结果"]) for r in out["规则"])
        print("%s %s\n    期望不通过：%s；实际不通过：%s；退出码 %d\n    %s" % (
            "✓" if good else "✗", os.path.relpath(path, ROOT),
            expect_fail or "无", failed or "无", code, status))
    # 命令行退出码
    import subprocess
    for rel, _, expect_code in (CASES[0], CASES[2]):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "check.py"), os.path.join(HERE, rel)],
                           capture_output=True, text=True)
        good = p.returncode == expect_code
        ok_all &= good
        print("%s 命令行 check.py %s 退出码 %d（期望 %d）" % ("✓" if good else "✗", rel, p.returncode, expect_code))
    # 模板应展示推荐组件，且 rules.json 记录了推荐组件
    import json
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    css = open(os.path.join(ROOT, "base.css"), encoding="utf-8").read()
    rules = json.load(open(os.path.join(ROOT, "rules.json"), encoding="utf-8"))
    need = ['class="sub"', 'class="meta"', 'class="status"', 'class="mtn"', 'class="act"',
            'class="chips"', 'class="chip"', 'aria-pressed="true"', 'class="slider"', '<output']
    missing = [n for n in need if n not in tpl] + [c for c in (".sub", ".meta", ".status", ".mtn", ".act", ".chips", ".chip", ".slider") if c not in css]
    good = not missing and len(rules.get("推荐组件", {}).get("组件", [])) == 5
    ok_all &= good
    print("%s 推荐组件：模板与 base.css 含全部组件%s；rules.json 记录 %d 个" % (
        "✓" if good else "✗", "" if not missing else "，缺少 %s" % missing, len(rules.get("推荐组件", {}).get("组件", []))))
    # LICENSE 须存在且含 MIT；rules.json 须含 v1.2.0 使用边界字段与 v1.3.0 字体规范字段
    license_path = os.path.join(ROOT, "LICENSE")
    license_ok = os.path.isfile(license_path)
    license_text = open(license_path, encoding="utf-8").read() if license_ok else ""
    good = license_ok and "MIT" in license_text
    ok_all &= good
    print("%s LICENSE：%s" % ("✓" if good else "✗", "存在且含 MIT 字样" if good else "缺少 LICENSE 或不含 MIT"))
    bounds = rules.get("使用边界") or {}
    eggs = bounds.get("可选彩蛋") or {}
    copyright_bounds = bounds.get("版权边界") or {}
    widescreen = rules.get("宽屏排版") or {}
    need_bounds = [
        widescreen.get("容器宽度"),
        widescreen.get("纵向留白"),
        widescreen.get("图表标题"),
        widescreen.get("SVG文字"),
        eggs.get("位置"),
        eggs.get("禁止位置"),
        eggs.get("同屏上限"),
        eggs.get("配色"),
        copyright_bounds.get("第三方版权角色"),
        copyright_bounds.get("公开仓库"),
        copyright_bounds.get("对外发布"),
    ]
    good = all(need_bounds) and eggs.get("同屏上限") == 2
    ok_all &= good
    print("%s 使用边界：rules.json 含宽屏排版与使用边界字段%s" % (
        "✓" if good else "✗", "" if good else "，缺少宽屏排版或使用边界字段"))
    # v1.3.0：标题书法字体离线嵌入规范与页脚出处
    font_spec = bounds.get("标题书法字体") or {}
    font_blob = " ".join(str(font_spec.get(k) or "") for k in (
        "适用范围", "推荐来源", "离线做法", "页脚备注", "许可边界"))
    need_font = [
        rules.get("版本") == "1.3.0",
        font_spec.get("适用范围"),
        font_spec.get("推荐来源"),
        font_spec.get("离线做法"),
        font_spec.get("页脚备注"),
        font_spec.get("许可边界"),
        "h1" in font_blob and ".seal" in font_blob,
        "Dongpo" in font_blob and "sushi" in font_blob,
        "pyftsubset" in font_blob and "WOFF2" in font_blob,
        "footer" in font_blob and "Arphic" in font_blob,
        "LICENSE" in font_blob,
    ]
    good = all(need_font)
    ok_all &= good
    print("%s 标题书法字体：rules.json 为 1.3.0 且含字体规范/出处字段%s" % (
        "✓" if good else "✗", "" if good else "，缺少 1.3.0 字体规范或出处字段"))
    print("\n测试%s" % ("全部通过" if ok_all else "有失败"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
