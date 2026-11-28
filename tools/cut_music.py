# -*- coding: utf-8 -*-
"""
マリモ用の音源を切り出すスクリプト

  使い方（Windows）:  py tools\\cut_music.py
  入力フォルダを変えたいとき:  py tools\\cut_music.py --input "D:\\どこか\\marimo-music"

・下の TRACKS を編集して、曲ごとに「元ファイル名・開始秒・終了秒・曲名・BPM」を書く
・指定区間を切り出し、冒頭2秒フェードイン／末尾3秒フェードアウトをかける
・128kbps の mp3 で、入力フォルダ内の output フォルダに出力する
・出力ファイル名は「連番_曲名_BPM.mp3」（例: 01_別れの曲_72.mp3）。連番は TRACKS の並び順
・ffmpeg が見つからなければ imageio-ffmpeg を pip で入れて、その中の ffmpeg を使う
"""

# ===================== ここを編集してください =====================

# 元のmp3が入っているフォルダ
INPUT_DIR = r"C:\Users\jinnb\Downloads\marimo-music"

# (元ファイル名, 開始秒, 終了秒, 曲名, BPM)
#   秒は 83.5 のような数値でも、"1:23.5" のような「分:秒」の文字列でもOK
TRACKS = [
    ("chopin_etude_op10_3.mp3", 0, 95, "別れの曲", 72),
    # ("satie_gymnopedie_1.mp3", "0:05", "2:10", "ジムノペディ第1番", 66),
]

FADE_IN_SEC = 2      # 冒頭のフェードイン秒数
FADE_OUT_SEC = 3     # 末尾のフェードアウト秒数
BITRATE = "128k"     # 出力ビットレート
OUTPUT_SUBDIR = "output"

# ================================================================

import argparse
import os
import re
import shutil
import subprocess
import sys


def find_ffmpeg():
    """PATH上のffmpegを探し、無ければ imageio-ffmpeg を入れてその同梱ffmpegを使う"""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # noqa: F401
    except ImportError:
        print("ffmpeg が見つからないので imageio-ffmpeg をインストールします…")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--user", "imageio-ffmpeg"])
        import site, importlib
        importlib.invalidate_caches()
        user_site = site.getusersitepackages()
        if user_site not in sys.path:
            sys.path.append(user_site)
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def to_seconds(v):
    """83.5 / "83.5" / "1:23.5" / "0:01:23.5" を秒(float)に変換"""
    if isinstance(v, (int, float)):
        return float(v)
    parts = str(v).strip().split(":")
    sec = 0.0
    for p in parts:
        sec = sec * 60 + float(p)
    return sec


def safe_name(s):
    """ファイル名に使えない文字と、区切りの _ を置き換える（BPMのパースを壊さないため）"""
    s = re.sub(r'[\\/:*?"<>|]', "-", str(s)).strip()
    return s.replace("_", "-")


def fmt_bpm(bpm):
    b = float(bpm)
    return str(int(b)) if b.is_integer() else str(b)


def main():
    ap = argparse.ArgumentParser(description="マリモ用の音源を切り出す")
    ap.add_argument("--input", default=INPUT_DIR, help="元のmp3が入っているフォルダ")
    ap.add_argument("--output", default=None, help="出力先（省略時は 入力フォルダ\\output）")
    args = ap.parse_args()

    in_dir = args.input
    out_dir = args.output or os.path.join(in_dir, OUTPUT_SUBDIR)
    if not os.path.isdir(in_dir):
        sys.exit(f"入力フォルダが見つかりません: {in_dir}")
    os.makedirs(out_dir, exist_ok=True)

    ffmpeg = find_ffmpeg()
    print(f"ffmpeg: {ffmpeg}")

    ok, ng = 0, 0
    for i, (src_name, start, end, title, bpm) in enumerate(TRACKS, start=1):
        src = os.path.join(in_dir, src_name)
        start_s, end_s = to_seconds(start), to_seconds(end)
        dur = end_s - start_s
        out_name = f"{i:02d}_{safe_name(title)}_{fmt_bpm(bpm)}.mp3"
        out_path = os.path.join(out_dir, out_name)

        if not os.path.isfile(src):
            print(f"[NG] {src_name}: 元ファイルがありません")
            ng += 1
            continue
        if dur <= FADE_IN_SEC + FADE_OUT_SEC:
            print(f"[NG] {src_name}: 区間が短すぎます（{dur:.1f}秒）。{FADE_IN_SEC + FADE_OUT_SEC}秒より長くしてください")
            ng += 1
            continue

        afilter = (
            f"afade=t=in:st=0:d={FADE_IN_SEC},"
            f"afade=t=out:st={dur - FADE_OUT_SEC:.3f}:d={FADE_OUT_SEC}"
        )
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{start_s:.3f}", "-t", f"{dur:.3f}", "-i", src,
            "-vn", "-map_metadata", "-1",          # ジャケット画像・元のタグは捨てる
            "-af", afilter,
            "-c:a", "libmp3lame", "-b:a", BITRATE,
            "-metadata", f"title={title}",
            out_path,
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print(f"[NG] {src_name}: ffmpeg エラー\n{r.stderr.strip()}")
            ng += 1
            continue
        print(f"[OK] {out_name}  ({start_s:.1f}s〜{end_s:.1f}s, {dur:.1f}秒)")
        ok += 1

    print(f"\n完了: 成功 {ok} / 失敗 {ng}  →  {out_dir}")
    if ng:
        sys.exit(1)


if __name__ == "__main__":
    main()
