"""界面布局自检：在任意平台（Windows / macOS / Linux）实测窗口、工具栏、键帽板是否被裁切或重叠。

为什么需要它：同一套 tkinter 控件在不同平台的主题与字体下宽高差别很大——
macOS 用 aqua 主题 + AppleSystemUIFont，实测比 Windows 宽 20%~25%、高 10%，
写死窗口尺寸会把右侧按钮切掉，而且 pack 是静默裁切，界面上看不出报错。

用法：
    python tools/layout_test.py             # 实测当前平台，出一张检查表
    python tools/layout_test.py --matrix    # 再跑 1.0 / 1.33 / 1.75 / 2.0 四档 tk scaling（模拟不同缩放屏）
    python tools/layout_test.py --waterfall # 连瀑布流窗口一起测

全部通过时返回码为 0，有失败项返回 1，方便接进 CI。
"""

from __future__ import annotations

import argparse
import sys
import tkinter as tk
import tkinter.font as tkfont

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from keylight.colortable import ColorTable            # noqa: E402
from keylight import smf                              # noqa: E402
from keylight.ui.app import App                       # noqa: E402
from keylight.ui.board import KEY_FONT                # noqa: E402
from keylight.ui.testkeys import KeyTestWindow        # noqa: E402
from keylight.ui.waterfall import WaterfallWindow     # noqa: E402

MIN_CAP_PX = 8          # 键帽可点击区的最小边长（pt）


def _rows(win):
    """取出窗口里所有工具栏/状态栏 Frame（直接子控件里的 ttk.Frame）。"""
    return [w for w in win.winfo_children() if isinstance(w, tk.ttk.Frame)]


def check_window(name: str, win, extra_canvas=None) -> list[tuple[str, bool, str]]:
    """对单个窗口做一组几何检查，返回 [(检查项, 是否通过, 说明)]。"""
    win.update_idletasks()
    win.update()
    out: list[tuple[str, bool, str]] = []

    client_w = win.winfo_width()
    client_h = win.winfo_height()

    # 1) 每条工具栏的“所需宽度”必须小于窗口客户区宽度，否则 pack 会静默切掉右侧控件
    worst = max(_rows(win), key=lambda w: w.winfo_reqwidth(), default=None)
    if worst is not None:
        need = worst.winfo_reqwidth()
        out.append((
            "工具栏不被裁切",
            need <= client_w,
            f"最宽一行需要 {need}pt，客户区 {client_w}pt（余量 {client_w - need:+}）",
        ))

    # 2) 每行的“所需高度”之和 + 键帽板高度要装得下
    rows_h = sum(w.winfo_reqheight() for w in _rows(win))
    out.append((
        "纵向装得下",
        rows_h <= client_h,
        f"各行合计 {rows_h}pt / 窗口 {client_h}pt",
    ))

    # 3) 键帽板画布必须完整落在窗口内
    board = getattr(win, "board", None)
    canvas = extra_canvas or (board.canvas if board is not None else None)
    if canvas is not None:
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        cx = canvas.winfo_rootx() - win.winfo_rootx()
        cy = canvas.winfo_rooty() - win.winfo_rooty()
        out.append((
            "键帽板在窗口内",
            cx >= 0 and cy >= 0 and cx + cw <= client_w + 1 and cy + ch <= client_h + 1,
            f"画布在窗口内位置 ({cx},{cy}) 尺寸 {cw}x{ch}",
        ))

        # 4) 键帽板上的图形都要落在画布内（bbox 贴边说明被切）
        #    瀑布流画布有刻意画出界的装饰文字/下落块，只查位置不查 bbox
        bbox = canvas.bbox("all") if extra_canvas is None else None
        if bbox:
            x0, y0, x1, y1 = bbox
            out.append((
                "画布内容不被切",
                x0 >= -1 and y0 >= -1 and x1 <= cw + 1 and y1 <= ch + 1,
                f"内容 bbox={(x0, y0, x1, y1)} 画布 {cw}x{ch}",
            ))

    # 5) 键帽之间不重叠、且可点击区不小于 MIN_CAP_PX
    if board is not None:
        caps = board.caps
        scale = getattr(board, "scale", 1.0)
        small = [c.name for c in caps if c.w * scale < MIN_CAP_PX or c.h * scale < MIN_CAP_PX]
        out.append((
            f"键帽可点击区 ≥ {MIN_CAP_PX}pt",
            not small,
            f"{len(caps)} 颗键，过小的：{small[:5] or '无'}",
        ))

        overlaps = []
        for i, a in enumerate(caps):
            for b in caps[i + 1:]:
                if (a.x < b.x + b.w - 0.5 and b.x < a.x + a.w - 0.5 and
                        a.y < b.y + b.h - 0.5 and b.y < a.y + a.h - 0.5):
                    overlaps.append(f"{a.name}/{b.name}")
        out.append((
            "键帽互不重叠",
            not overlaps,
            f"重叠对：{overlaps[:6] or '无'}",
        ))

        # 6) 键帽板有没有超出画布（右/下留白够不够）
        board_w = max(c.x + c.w for c in caps) * scale
        board_h = max(c.y + c.h for c in caps) * scale
        out.append((
            "键帽板留有边距",
            board_w <= canvas.winfo_width() and board_h <= canvas.winfo_height(),
            f"键帽板 {board_w:.0f}x{board_h:.0f}pt，画布 {canvas.winfo_width()}x{canvas.winfo_height()}pt",
        ))

    # 7) 键帽字体在本机真的存在（macOS 没有 Segoe UI，会静默回落到别的字体）
    fams = set(tkfont.families(win))
    out.append((
        f"字体可用（{KEY_FONT}）",
        KEY_FONT in fams,
        f"系统字体数 {len(fams)}",
    ))

    return [(f"{name} · {k}", v, d) for k, v, d in out]



def check_cap_paint(app) -> list[tuple[str, bool, str]]:
    """每颗有灯的键帽是否都能单独上色。

    这条是为了抓一个真实 bug：layout.json 里主键区数字行和小键盘数字键同名（1x…0x），
    Board 原先按 cap.name 存 canvas item，会被后画的小键盘覆盖，
    结果物理键盘上 1-0 亮着、界面上那几格永远是暗的。
    """
    from keylight.ui.board import CAP_OFF
    table = app.user_table
    snap = bytes(table.data)                          # 先存档，自检不能把用户配色改成白色
    table.fill((255, 255, 255))                       # 全白，凡是 refresh 不到的都会留暗色
    app.board.refresh()
    app.update_idletasks()
    dark = []
    for i, cap in enumerate(app.board.caps):
        if cap.index == 0:
            continue                                   # 无字占位键固件没灯
        rid = app.board._items[i]
        if app.board.canvas.itemcget(rid, "fill").upper() == CAP_OFF.upper():
            dark.append(cap.label or cap.name)
    table.data[:] = snap                              # 还原用户配色并重画
    app.board.refresh()
    ok = not dark
    detail = "全部键帽可单独上色" if ok else f"仍是暗的（{len(dark)} 颗）：{', '.join(dark[:12])}"
    return [("键帽板 · 每颗键都能单独上色（数字行不与小键盘串位）", ok, detail)]

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", action="store_true", help="跑多档 tk scaling")
    ap.add_argument("--waterfall", action="store_true", help="连瀑布流窗口一起测")
    ap.add_argument("--testwin", action="store_true", help="连按键测试窗口一起测")
    args = ap.parse_args()

    results: list[tuple[str, bool, str]] = []

    app = App()
    app.update_idletasks()
    scaling = float(app.tk.call("tk", "scaling"))
    print(f"平台 {sys.platform} · 主题 {app.tk.call('ttk::style', 'theme', 'use')} · tk scaling {scaling:.3f}")
    print(f"窗口 {app.winfo_width()}x{app.winfo_height()} · 屏幕 {app.winfo_screenwidth()}x{app.winfo_screenheight()}")
    results += check_window("主窗", app)
    results += check_cap_paint(app)

    if args.waterfall:
        song = smf.load(str(__import__("pathlib").Path(__file__).resolve().parents[1] / "samples" / "little-star.mid"))
        wf = WaterfallWindow(app, song, None, ColorTable())
        wf.update_idletasks()
        wf.update()
        results += check_window("瀑布流", wf, extra_canvas=wf.canvas)
        wf.destroy()

    if args.testwin:
        tw = KeyTestWindow(app)
        tw.update_idletasks()
        tw.update()
        results += check_window("按键测试", tw)
        tw.destroy()

    if args.matrix:
        base = app.geometry()
        for s in (1.0, 1.3333, 1.75, 2.0):
            app.tk.call("tk", "scaling", s)
            app.geometry(base)          # 复位到同一尺寸，单纯看控件变宽后是否溢出
            app.update_idletasks()
            app.update()
            results += check_window(f"tk scaling {s}", app)

    app.destroy()

    width = max(len(k) for k, _, _ in results) + 2
    ok_all = True
    for k, ok, detail in results:
        ok_all &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {k.ljust(width)} {detail}")
    print("\n结论：" + ("全部通过" if ok_all else "存在失败项，需要调整布局"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
