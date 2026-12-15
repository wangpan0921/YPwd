#!/usr/bin/env python3
"""
把 YPwd 新版本的下载信息同步到 wangpan0921/money 的 apps/ypwd/index.html。

APK 本身已由 upload_qiniu.py 传到七牛云（YPwd-v<ver>.apk），这里只改页面：
  - 版本号     <span id="ypwdVersion">
  - 文件大小   <span id="ypwdSize">
  - 更新日期   <span id="ypwdDate">
  - 按钮文字   <span id="ypwdBtnVersion">
  - 下载链接   <a id="downloadLink" href="https://dl.icey.wang/YPwd-v<ver>.apk?attname=...">
任一处没匹配上就报错退出，避免页面结构变了却悄悄发出半新半旧的页面。

由 .github/workflows/release.yml 的 deploy-to-money job 调用：
    python .github/scripts/deploy_to_money.py --money-dir money --apk YPwd-v1.3.0.apk --version 1.3.0
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
import zoneinfo
from pathlib import Path

# 下载后保存的文件名：「密码管理器.apk」
ATTNAME = "%E5%AF%86%E7%A0%81%E7%AE%A1%E7%90%86%E5%99%A8.apk"


def replace_once(html: str, pattern: str, repl: str, label: str) -> str:
    new, n = re.subn(pattern, repl, html, count=1)
    if n != 1:
        sys.exit(f"::error::apps/ypwd/index.html 里找不到「{label}」（{pattern}），页面结构可能变了")
    return new


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--money-dir", required=True, type=Path, help="已 checkout 的 money 仓库根目录")
    parser.add_argument("--apk", required=True, type=Path, help="本次发布的 APK（用来取文件大小）")
    parser.add_argument("--version", required=True, help="版本号 x.y.z，不带 v")
    parser.add_argument("--domain", default="https://dl.icey.wang", help="七牛下载域名")
    parser.add_argument("--date", help="覆盖更新日期文案；默认 Asia/Shanghai 今天")
    args = parser.parse_args()

    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        sys.exit(f"::error::--version 必须是 x.y.z，当前 {args.version!r}")
    page = args.money_dir / "apps" / "ypwd" / "index.html"
    if not page.is_file():
        sys.exit(f"::error::money 仓库里没有 {page}")
    if not args.apk.is_file():
        sys.exit(f"::error::找不到 APK {args.apk}")

    size_mb = args.apk.stat().st_size / 1024 / 1024
    size_str = f"{size_mb:.1f} MB"
    if args.date:
        date_str = args.date
    else:
        d = datetime.datetime.now(zoneinfo.ZoneInfo("Asia/Shanghai")).date()
        date_str = f"{d.year} 年 {d.month} 月 {d.day} 日"
    v = args.version
    url = f"{args.domain.rstrip('/')}/YPwd-v{v}.apk?attname={ATTNAME}"

    # newline="" 保留原文件的换行符，避免整页出现无意义的 diff
    with page.open(encoding="utf-8", newline="") as f:
        html = f.read()
    before = html
    html = replace_once(html, r'(<span[^>]*id="ypwdVersion"[^>]*>)[^<]*(</span>)', rf"\g<1>v{v}\g<2>", "版本号")
    html = replace_once(html, r'(<span[^>]*id="ypwdSize"[^>]*>)[^<]*(</span>)', rf"\g<1>{size_str}\g<2>", "文件大小")
    html = replace_once(html, r'(<span[^>]*id="ypwdDate"[^>]*>)[^<]*(</span>)', rf"\g<1>{date_str}\g<2>", "更新日期")
    html = replace_once(html, r'(<span[^>]*id="ypwdBtnVersion"[^>]*>)[^<]*(</span>)', rf"\g<1>(v{v})\g<2>", "按钮版本号")
    html = replace_once(html, r'(<a\s+href=")[^"]*("[^>]*id="downloadLink")', rf"\g<1>{url}\g<2>", "下载链接")

    if html == before:
        print("[deploy] 页面已经是这个版本，无需修改")
    else:
        with page.open("w", encoding="utf-8", newline="") as f:
            f.write(html)
    print(f"[deploy] v{v}  {size_str}  {date_str}  {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
