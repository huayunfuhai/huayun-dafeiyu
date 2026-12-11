"""语音「句尾是否上扬」的量化分析（需要 librosa）。

做法：RMS 切句 → pyin 提基频 → 比较每句「结尾 0.2 秒」与「句中部」的平均音高差（半音）。
末段 Δ 为正说明结尾比中段高（上扬）；绝对值 > 1 半音人耳可辨。

用法：
    python tools\\voice\\analyze_intonation.py <文件或目录> [...]
    python tools\\voice\\analyze_intonation.py --dir 输出目录 --recursive

依赖：librosa、numpy（本地 TTS 的虚拟环境里通常已有；框架自带 Python 里一般没有，
所以建议用 TTS 那个解释器跑本脚本）。

不内置任何参考音频路径：要对比，就把参考文件一起传进来。
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

HOP = 160
FRAME = 2048
TAIL_SECONDS = 0.2


def _libs():
    try:
        import librosa  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415
    except ImportError as error:
        print(f"[BAD] 缺少依赖：{error.name}（用 TTS 的虚拟环境跑，或 pip install librosa）")
        raise SystemExit(2)
    return librosa, np


def segments(y, sr, librosa, np):
    """按能量切出有声段，返回 [(start_frame, end_frame)]。"""
    rms = librosa.feature.rms(y=y, frame_length=FRAME, hop_length=HOP)[0]
    threshold = max(0.01, float(rms.mean()) * 0.25)
    voiced = rms > threshold
    runs, start = [], None
    for index, flag in enumerate(voiced):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, len(voiced)))
    minimum = int(0.25 * sr / HOP)
    return [(a, b) for a, b in runs if b - a >= minimum]


def semitone_delta(f0, a, b, sr, np):
    """结尾 TAIL_SECONDS 与中段的音高差（半音）。"""
    import math

    segment = f0[a:b]
    voiced = segment[~np.isnan(segment)]
    if voiced.size < 4:
        return None
    tail_frames = max(1, int(TAIL_SECONDS * sr / HOP))
    middle = voiced[: max(1, voiced.size - tail_frames)]
    tail = voiced[-tail_frames:]
    if middle.size == 0 or tail.size == 0:
        return None
    ratio = float(np.median(tail)) / float(np.median(middle))
    if ratio <= 0:
        return None
    return 12.0 * math.log2(ratio)


def analyse(path: Path, librosa, np):
    y, sr = librosa.load(str(path), sr=None, mono=True)
    f0, _, _ = librosa.pyin(y, fmin=65, fmax=500, sr=sr, frame_length=FRAME, hop_length=HOP)
    rows = []
    for a, b in segments(y, sr, librosa, np):
        delta = semitone_delta(f0, a, b, sr, np)
        if delta is not None:
            rows.append(delta)
    return rows


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

    parser = argparse.ArgumentParser(description="句尾上扬量化")
    parser.add_argument("paths", nargs="*", help="音频文件或目录")
    parser.add_argument("--recursive", action="store_true", help="目录递归")
    args = parser.parse_args(argv)

    targets: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_dir():
            pattern = "**/*" if args.recursive else "*"
            targets += [p for p in path.glob(pattern) if p.suffix.lower() in {".wav", ".flac", ".mp3"}]
        elif path.is_file():
            targets.append(path)
    if not targets:
        parser.print_help()
        return 2

    librosa, np = _libs()
    print(f"{'文件':<44}{'句数':>5}{'末段Δ(中位)':>14}{'上扬句':>8}")
    print("-" * 72)
    for path in targets:
        try:
            deltas = analyse(path, librosa, np)
        except Exception as error:  # noqa: BLE001 - 单个文件失败不该中断整批
            print(f"{path.name[:42]:<44}  读取失败：{error}")
            continue
        if not deltas:
            print(f"{path.name[:42]:<44}{'0':>5}{'-':>14}{'-':>8}")
            continue
        rising = sum(1 for d in deltas if d > 1.0)
        print(f"{path.name[:42]:<44}{len(deltas):>5}{np.median(deltas):>+14.2f}{rising:>8}")
    print("\n判读：末段 Δ > +1.00 半音算上扬；越接近 0 越平。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
