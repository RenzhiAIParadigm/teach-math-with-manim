"""render_check.py — AI 生成 Manim 代码后的强制渲染验证（跨平台）

用法：python render_check.py <file.py> <SceneName>
退出码 0 = RENDER_OK；非 0 = RENDER_FAILED（AI 自修复闭环据此判断）。
验证用最低画质 -ql（480p），速度是 1080p 的 4~6 倍；通过后再用 -pqh 出片。

注意：临时产物目录建在当前工作区内（前缀 .manim_check_，用完自动删除）。
不要用系统临时目录——Windows 上 MiKTeX 的 dvisvgm 跨盘转换会静默失败
（cwd 与 dvi 不同盘时退出码 -4、无任何报错输出，2026-09-02 实机抓获）。
目录用 os.makedirs 默认权限创建、不走 tempfile：受限令牌下 tempfile 的
mkdir(mode=0o700) 会写出连自己都读不了的目录（2026-12-10 抓获），
清理一律 ignore_errors，绝不把渲染成功误报成失败。
"""

import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(sys.argv) < 3:
        print("用法：python render_check.py <file.py> <SceneName>")
        return 2
    file, scene = sys.argv[1], sys.argv[2]
    if not Path(file).is_file():
        print(f"RENDER_FAILED: 文件不存在 {file}")
        return 2

    media = os.path.join(".", f".manim_check_{uuid.uuid4().hex[:8]}")
    os.makedirs(media)  # 默认权限，绕开 tempfile 的 mode=0o700
    try:
        cmd = [sys.executable, "-m", "manim", "-ql", "--disable_caching",
               "--media_dir", media, file, scene]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=600)
        except subprocess.TimeoutExpired:
            print("RENDER_FAILED: 渲染超时（超过 600 秒）")
            return 1
        log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    finally:
        # 清理失败不许掩盖渲染结论（见文件头 2026-12-10 说明）
        shutil.rmtree(media, ignore_errors=True)

    # manim 的报错走 stderr；渲染成功标志是 "Rendered" 或文件产物
    failed = (proc.returncode != 0
              or re.search(r"Traceback \(most recent call last\)", log))
    if failed:
        tail = "\n".join(log.strip().splitlines()[-25:])
        print("RENDER_FAILED\n---- 报错尾部 ----\n" + tail)
        return 1

    warnings = [
        line.strip() for line in log.splitlines()
        if re.search(r"\bWARNING\b|warn_missing_font|missing font", line, re.I)
    ]
    print("RENDER_OK")
    if warnings:
        print("---- 告警（请核对字体回退/缺失） ----")
        for w in warnings:
            print(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
