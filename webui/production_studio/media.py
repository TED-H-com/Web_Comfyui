"""Bounded CPU media analysis, subtitles and reproducible FFmpeg assembly."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import threading
import sys

from .model import FORMATS, PAN_FITS, SDR_PROFILES, StudioError, clip_duration, duration, migrate, number, referenced_assets, resolved_captions

DEMUXERS = "mov,matroska,webm,mp3,wav,flac,ogg,image2,png_pipe,jpeg_pipe,webp_pipe"


def input_args(path):
    # Never accept playlist/concat/network inputs disguised as uploaded media.
    return ["-protocol_whitelist", "file,pipe", "-format_whitelist", DEMUXERS, "-i", str(path)]


def run(args, timeout=60, cwd=None):
    result = subprocess.run(args, check=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, cwd=cwd)
    if result.returncode:
        # FFmpeg stderr can contain private paths and uploaded text.
        raise StudioError("媒體處理失敗，請確認素材可以播放且格式受支援")
    return result.stdout


def probe(path):
    raw = run(["ffprobe", "-v", "error", *input_args(path), "-show_streams", "-show_format", "-of", "json"], 25)
    try:
        data = json.loads(raw)
        streams = data.get("streams") if isinstance(data, dict) else None
        if not isinstance(streams, list) or not 1 <= len(streams) <= 16:
            raise ValueError()
        if not all(isinstance(s, dict) and isinstance(s.get("disposition", {}), dict) for s in streams):
            raise ValueError()
        metadata = data.get("format", {})
        if not isinstance(metadata, dict):
            raise ValueError()
        video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), {})
        audio = any(s.get("codec_type") == "audio" for s in streams)
        seconds = float(metadata.get("duration", video.get("duration", 0)) or 0)
        w, h = int(video.get("width", 0)), int(video.get("height", 0))
        if not math.isfinite(seconds) or seconds < 0 or not (video or audio):
            raise ValueError()
        if video and (min(w, h) <= 0 or w * h > 4096 * 4096):
            raise ValueError()
    except (TypeError, ValueError, OverflowError, RecursionError) as error:
        raise StudioError("素材尺寸、長度或軌道數量不受支援") from error
    return {"duration": round(seconds, 6), "width": w, "height": h, "has_audio": audio}


def analyze_audio(path, *, offset=0, length=1200):
    """Estimate transients/tempo and emotion stages; never claim beat certainty.

    Energy-stage thresholds adapted from Dreamfab mv/audio/emotion_map.py (MIT).
    The envelope detector is Castle's bounded NumPy implementation, avoiding a
    heavyweight new runtime or whole-song unbounded loading.
    """
    import numpy as np
    raw = run(["ffmpeg", "-v", "error", "-threads", "1", *input_args(path), "-ss", str(offset), "-t", str(length), "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "pipe:1"], 90)
    wave = np.frombuffer(raw, dtype="<f4")
    if len(wave) < 8000 or not np.isfinite(wave).all():
        raise StudioError("音訊至少需要一秒且必須可解碼")
    hop = 160
    frames = wave[:len(wave) // hop * hop].reshape(-1, hop)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    onset = np.maximum(0, np.diff(rms, prepend=rms[0]))
    step, seconds = hop / 8000, len(wave) / 8000
    threshold = max(float(np.percentile(onset, 85)), float(onset.max()) * .08, 1e-5)
    candidates = [i for i in range(1, len(onset) - 1) if onset[i] >= threshold and onset[i] > onset[i - 1] and onset[i] >= onset[i + 1]]
    hits = []
    for i in sorted(candidates, key=lambda i: -onset[i]):
        if all(abs(i - j) * step >= .18 for j in hits):
            hits.append(i)
        if len(hits) >= 6000:
            break
    hits.sort()
    # Autocorrelation in a bounded 60..180 BPM range, no O(n^2) correlation.
    lags = range(round(60 / 180 / step), round(60 / 60 / step) + 1)
    scores = [(float(np.dot(onset[:-lag], onset[lag:])), lag) for lag in lags if lag < len(onset)]
    score, lag = max(scores, default=(0, 25))
    energy = float(np.dot(onset, onset))
    confidence = min(1, score / max(energy, 1e-10))
    tempo = round(60 / (lag * step), 1) if energy > 1e-8 and len(hits) >= 3 and confidence >= .08 else None
    period = lag * step if tempo else .5
    origin = max(hits, key=lambda i: onset[i]) * step if hits else 0
    origin %= period
    beats = [round(origin + i * period, 3) for i in range(int((seconds - origin) / period) + 1)] if tempo else []
    bar_edges = [0.0] + [b for b in beats[::4] if .1 < b < seconds - .001] + [seconds]
    if not beats:
        bar_edges = list(np.arange(0, seconds, 2)) + [seconds]
    e = np.array([float(rms[int(a / step):max(int(a / step) + 1, int(b / step))].mean()) for a, b in zip(bar_edges, bar_edges[1:])])
    lo, hi = np.percentile(e, (3, 90))
    en = np.clip((e - lo) / max(1e-6, hi - lo), 0, 1)
    sm = np.convolve(en, np.ones(3) / 3, "full")[1:len(en) + 1]
    sections = []
    for i, v in enumerate(en):
        prev = en[i - 1] if i else v
        delta = sm[i] - (sm[i - 2] if i >= 2 else sm[i])
        stage = "drop" if prev - v > .35 else "peak" if v > .7 else "build" if delta > .12 else "low" if v < .45 else "mid"
        cuts = {"peak": "1–2 拍", "build": "每小節", "mid": "1–2 小節", "low": "長鏡頭", "drop": "留白"}[stage]
        sections.append({"start": round(bar_edges[i], 3), "end": round(bar_edges[i + 1], 3), "energy": round(float(v), 3), "stage": stage, "cuts": cuts})
    # Low energy gaps are not labelled vocal breaths without an isolated vocal.
    quiet = rms < max(float(np.percentile(rms, 60)) * .15, 1e-5)
    gaps, start = [], None
    for i, value in enumerate([*quiet, False]):
        if value and start is None:
            start = i
        elif not value and start is not None:
            if .35 <= (i - start) * step <= 4:
                gaps.append({"start": round(start * step, 3), "end": round(i * step, 3)})
            start = None
    stride = max(1, math.ceil(len(rms) / 600))
    waveform = [round(float(rms[i:i + stride].max()), 5) for i in range(0, len(rms), stride)]
    return {"duration": round(seconds, 3), "tempo": tempo, "confidence": round(confidence, 3), "beats": beats,
            "onsets": [round(i * step, 3) for i in hits], "strong": [round(i * step, 3) for i in sorted(hits, key=lambda i: -onset[i])[:24]],
            "waveform": waveform, "sections": sections, "quiet_gaps": gaps,
            "method": "castle-envelope-v1", "note": "節拍為估計，請試聽後套用；低能量停頓不等於人聲換氣。"}


def stamp(t, ass=False):
    n = round(t * (100 if ass else 1000))
    scale = 100 if ass else 1000
    s, fraction = divmod(n, scale)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}:{m:02}:{s:02}.{fraction:02}" if ass else f"{h:02}:{m:02}:{s:02},{fraction:03}"


def align_audio(reference, clip, *, expected, clip_start, clip_length, reference_duration):
    """Audio placement QC, inspired by Dreamfab's ±3-second lipsync alignment.

    Uses normalized RMS-envelope correlation, not a claim about visual mouth
    motion. A weak or silent match returns no suggested timing adjustment.
    """
    import numpy as np
    step = .01
    start = max(0, expected - 3)
    end = min(reference_duration, expected + 3 + clip_length)
    def envelope(path, offset, length):
        raw = run(["ffmpeg", "-v", "error", "-threads", "1", *input_args(path), "-ss", str(offset), "-t", str(length), "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "pipe:1"], 45)
        samples = np.frombuffer(raw, dtype="<f4")
        count = len(samples) // 80
        return np.sqrt(np.mean(samples[:count * 80].reshape(-1, 80) ** 2, axis=1))
    ref, candidate = envelope(reference, start, end - start), envelope(clip, clip_start, clip_length)
    if len(candidate) < 50 or not np.isfinite(candidate).all() or not np.isfinite(ref).all():
        raise StudioError("音訊對齊至少需要 0.5 秒可解碼音軌")
    candidate = candidate - candidate.mean()
    norm = float(np.linalg.norm(candidate))
    best, best_offset = -1, None
    if norm > 1e-5:
        for offset in range(min(601, len(ref) - len(candidate) + 1)):
            segment = ref[offset:offset + len(candidate)]
            segment = segment - segment.mean()
            score = float(np.dot(segment, candidate)) / max(1e-10, float(np.linalg.norm(segment)) * norm)
            if score > best:
                best, best_offset = score, offset
    matched = round(start + best_offset * step, 3) if best_offset is not None and best >= .5 else None
    return {"expected": expected, "matched": matched, "delta": round(matched - expected, 3) if matched is not None else None,
            "correlation": round(max(0, min(1, best)), 3), "needs_review": matched is None or abs(matched - expected) > .08,
            "note": "僅比對音軌位置；請觀看成片確認口型。低相關不會提供自動調整值。"}


def _ass_text(value):
    return value.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\r", "")


def subtitle_files(doc, width, height):
    srt = "\n\n".join(f"{i + 1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for i, c in enumerate(doc["captions"])) + "\n"
    style = doc["caption_style"]
    size = round(min(width, height) * (.058 if style == "pop" else .043))
    outline, border = (2, 3) if style in {"box", "band"} else (2, 1)
    primary = "&H0000DFFF" if style == "pop" else "&H00FFFFFF"
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK TC,{size},{primary},&H0000DFFF,&H00202020,&H80000000,-1,0,0,0,100,100,0,0,{border},{outline},0,2,{round(width*.06)},{round(width*.06)},{round(height*.08)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if doc.get("watermark"):
        mark = _ass_text(doc["watermark"])
        tags = rf"{{\an9\pos({round(width*.96)},{round(height*.035)})\fs{max(10,round(min(width,height)*.033))}\alpha&H8C&}}"
        ass += f"Dialogue: 1,{stamp(0, True)},{stamp(duration(doc), True)},Default,,0,0,0,,{tags}{mark}\n"
    cursor = 0.0
    for clip in doc.get("clips", []):
        end = cursor + clip_duration(clip, doc["fps"])
        if clip.get("chapter"):
            heading = _ass_text(clip["chapter"])
            tags = rf"{{\an8\pos({width//2},{round(height*.14)})\fs{max(10,round(min(width,height)*.056))}}}"
            ass += f"Dialogue: 1,{stamp(cursor, True)},{stamp(end, True)},Default,,0,0,0,,{tags}{heading}\n"
        cursor = end
    for index, c in enumerate(doc["captions"]):
        # Uploaded text is text, never ASS override tags/drawing commands.
        value = _ass_text(c["text"])
        if style in {"karaoke", "ktv"} and c.get("words"):
            parts, cursor = [], c["start"]
            for word in c["words"]:
                clean = _ass_text(word["text"]).replace("\n", " ")
                gap = max(0, round((word["start"] - cursor) * 100))
                if gap:
                    parts.append("{\\k" + str(gap) + "}\\h")
                parts.append("{\\kf" + str(max(1, round((word["end"] - word["start"]) * 100))) + "}" + clean)
                cursor = word["end"]
            value = "".join(parts)
        elif style in {"karaoke", "ktv"}:
            tokens = re.findall(r"[A-Za-z0-9']+\s*|[^\n]|\n", value)
            total = round((c["end"] - c["start"]) * 100)
            count = max(1, sum(t != "\n" for t in tokens))
            n = 0
            parts = []
            for token in tokens:
                if token == "\n":
                    parts.append(r"\N")
                else:
                    span = round((n + 1) * total / count) - round(n * total / count)
                    parts.append("{\\kf" + str(span) + "}" + token)
                    n += 1
            value = "".join(parts)
        else:
            value = value.replace("\n", r"\N")
        start = c["start"]
        if style == "ktv":
            # Alternate rows. Keep the lower right edge clear of portrait controls.
            row = index % 2
            portrait = height >= 1.5 * width
            x = (width - round(width * (170/1080 if portrait else .08))) if row else round(width * (60/1080 if portrait else .08))
            y = round(height * ((.77, .825) if portrait else (.82, .92))[row])
            previous = doc["captions"][index-2]["end"] if index >= 2 else 0
            show = min(start, max(previous, start - 1, 0))
            delay = round((start - show) * 100)
            value = rf"{{\an{3 if row else 1}\pos({x},{y})\k{delay}}}\h" + value
            start = show
        if style == "pop":
            value = r"{\fad(80,80)\fscx108\fscy108\t(0,120,\fscx100\fscy100)}" + value
        ass += f"Dialogue: 0,{stamp(start, True)},{stamp(c['end'], True)},Default,,0,0,0,,{value}\n"
    return srt, ass


def tempo_filters(speed):
    values = []
    while speed > 2:
        values.append("atempo=2")
        speed /= 2
    while speed < .5:
        values.append("atempo=0.5")
        speed *= 2
    return ",".join([*values, f"atempo={speed:.8f}"])


def _shot_rgb(clip, asset, path):
    # A single bounded sample per source clip, shared across export formats.
    seek = ["-ss", str((clip["in"] + clip["out"]) / 2)] if asset["kind"] == "video" else []
    raw = run(["ffmpeg", "-v", "error", "-threads", "1", *seek, *input_args(path),
               "-frames:v", "1", "-vf", "scale=32:32:flags=area", "-pix_fmt", "rgb24",
               "-f", "rawvideo", "-"], 20)
    if len(raw) != 32 * 32 * 3:
        raise StudioError("無法擷取對色參考幀")
    return tuple(round(sum(raw[i::3]) / 1024) for i in range(3))


def _color_shift(previous, current):
    return [max(-32, min(32, a-b)) for a, b in zip(previous, current)]


def _output_color(doc):
    if not doc.get("color_profile"):
        return "null", []
    matrix, levels = SDR_PROFILES[doc["color_profile"]]
    # Convert after compositing, including captions and cutaways. Re-encoding
    # tags alone would leave levels and YCbCr coefficients unchanged.
    conversion = (
        f"format=gbrp,scale=iw:ih:out_color_matrix={matrix}:out_range={levels},format=yuv420p,"
        f"setparams=colorspace={matrix}:range={levels}"
    )
    return conversion, ["-colorspace", matrix, "-color_range", levels]


def _framing_filters(c, fps, width, height, shifts, offset=0, background=None):
    filters = []
    if background is not None:
        frames = max(1, round(clip_duration(c, fps) * fps) - 1)
        travel = c["parallax"]["travel"]
        progress = f"clip((n-1+{offset})/{frames},0,1)"
        back_x = f"(iw-ow)*(.5+{travel}*(clip((n+{offset})/{frames},0,1)-.5))"
        front_x = f"(W-w)/2+W*{travel}*({progress}-.5)"
        filters.append("format=rgba")
        if key := c.get("key"):
            filters.append(f"colorkey=0x{key['color']}:{key['tolerance']:.5f}:0.03")
        filters.append(
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,setsar=1[near];"
            f"[{background}:v]fps={fps},scale={width*11//10}:{height*11//10}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}:x='min(iw-ow,max(0,{back_x}))':y=(ih-oh)/2,setsar=1[far];"
            f"[far][near]overlay=x='{front_x}':y=(H-h)/2:shortest=1:format=rgb"
        )
    elif key := c.get("key"):
        filters.append(
            "format=rgba,split=2[plate][screen];"
            f"[plate]format=rgb24,drawbox=color=0x{key['background']}:t=fill[solid];"
            f"[screen]colorkey=0x{key['color']}:{key['tolerance']:.5f}:0.03[keyed];"
            "[solid][keyed]overlay=shortest=1:format=rgb"
        )
    if background is None:
        if c["fit"] == "panorama":
            yaw = (c["focus_x"] - .5) * 360
            pitch = (.5 - c["focus_y"]) * 180
            filters.append(f"v360=input=e:output=flat:yaw={yaw:.5f}:pitch={pitch:.5f}:d_fov=100:w={width}:h={height}")
        elif c["fit"] in {"band", "square"}:
            side = min(width, height)
            box = f"{side}:{side}" if c["fit"] == "square" else f"{width}:{height}"
            filters.append(
                f"split=2[back][front];[back]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},gblur=sigma=22,eq=brightness=-0.15[bg];"
                f"[front]scale={box}:force_original_aspect_ratio=decrease:force_divisible_by=2[fg];"
                "[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1"
            )
        elif c["fit"] == "contain":
            filters += [f"scale={width}:{height}:force_original_aspect_ratio=decrease", f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"]
        else:
            filters += [f"scale={width}:{height}:force_original_aspect_ratio=increase", f"crop={width}:{height}:(iw-ow)*{c['focus_x']}:(ih-oh)*{c['focus_y']}"]
            if c["fit"] in ("push", "pull", *PAN_FITS):
                frames = max(1, round(clip_duration(c, fps) * fps))
                x, y = c["focus_x"], c["focus_y"]
                if c["fit"] in PAN_FITS:
                    zoom = "1.2"
                    progress = f"min(1,(on+{offset})/{max(1, frames - 1)})"
                    if c["fit"] in ("pan_left", "pan_up"):
                        progress = "1-" + progress
                    if c["fit"] in ("pan_left", "pan_right"):
                        x = progress
                    else:
                        y = progress
                else:
                    zoom = f"min(1.08,1+(on+{offset})*0.08/{frames})" if c["fit"] == "push" else f"max(1,1.08-(on+{offset})*0.08/{frames})"
                filters.append(f"zoompan=z='{zoom}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d=1:s={width}x{height}:fps={fps}")
    if shifts is not None:
        filters.append("lutrgb=" + ":".join(f"{ch}=val{delta:+d}" for ch, delta in zip("rgb", shifts)))
    finish = c.get("finish", {})
    if strength := finish.get("denoise"):
        filters.append(f"hqdn3d={strength:.4f}")
    if any(key in finish for key in ("brightness", "contrast", "saturation")):
        filters.append(f"eq=brightness={finish.get('brightness', 0):.5f}"
                       f":contrast={finish.get('contrast', 1):.5f}:saturation={finish.get('saturation', 1):.5f}")
    if amount := finish.get("sharpen"):
        filters.append(f"unsharp=5:5:{amount:.4f}:5:5:0")
    if particles := c.get("particles"):
        snow = particles["style"] == "snow"
        color = "white" if snow else "0xffa340"
        seconds = f"((n-1+{offset})/{fps})"
        for i in range(particles["count"]):
            # Fixed phases keep the same particles at each preview and export frame.
            phase = (i * .618034 + .08) % 1
            y0 = (i * .414214 + .13) % 1
            speed = (.13 + i % 4 * .025) * (1 if snow else -1)
            size = 2 * max(3, round(min(width, height) * (.006 + .002 * (i % 3))))
            x = f"W*({phase}+.035*sin({i}+1.5*{seconds}))"
            y = f"H*mod({y0}+{speed}*{seconds}+1000,1)"
            filters.append(
                f"null[scene{i}];color=c={color}:s={size}x{size}:r={fps},format=yuva420p,"
                "geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                f"a='230*clip(1-4*(pow(X/W-.5,2)+pow(Y/H-.5,2)),0,1)'[spark{i}];"
                f"[scene{i}][spark{i}]overlay=x='{x}':y='{y}':shortest=1"
            )
    if mask := c.get("mask"):
        frames = max(1, round(clip_duration(c, fps) * fps) - 1)
        progress = f"clip((n-1+{offset})/{frames},0,1)"
        mw = max(2, 2 * round(width * mask["width"] / 2))
        mh = max(2, 2 * round(height * mask["height"] / 2))
        x = f"clip(W*({mask['x']}+({mask['end_x']-mask['x']})*{progress})-w/2,0,W-w)"
        y = f"clip(H*({mask['y']}+({mask['end_y']-mask['y']})*{progress})-h/2,0,H-h)"
        filters.append(
            f"format=yuv420p,split[base][block];[block]crop={mw}:{mh}:0:0,drawbox=color=black:t=fill[obscured];"
            f"[base][obscured]overlay=x='{x}':y='{y}':shortest=1"
        )
    return filters + ["setsar=1", "format=yuv420p"]


_preview_slots = threading.BoundedSemaphore(2)


def framing_preview(doc, assets, resolve, clip_id, fmt, position):
    """Preview framing only, using the export transform at one output frame."""
    position = number(position, 0, 1, "預覽位置")
    i = next((n for n, c in enumerate(doc["clips"]) if c["id"] == clip_id), None)
    if i is None or fmt not in doc["formats"]:
        raise StudioError("請選擇作品中的鏡頭與輸出格式")
    if not _preview_slots.acquire(blocking=False):
        raise StudioError("構圖預覽忙碌，請稍後重試")
    try:
        clip = doc["clips"][i]
        asset = assets[clip["asset_id"]]
        shifts = None
        if i and clip.get("match_previous"):
            previous = doc["clips"][i-1]
            other = assets[previous["asset_id"]]
            shifts = _color_shift(_shot_rgb(previous, other, resolve(other)),
                                  _shot_rgb(clip, asset, resolve(asset)))
        width, height = (n // 3 for n in FORMATS[fmt])
        fps = doc["fps"]
        offset = round(position * max(0, round(clip_duration(clip, fps) * fps) - 1))
        seek = clip["in"] + offset * clip["speed"] / fps
        args = ["-ss", f"{seek:.6f}"] if asset["kind"] == "video" else []
        args += input_args(resolve(asset))
        background = None
        if layers := clip.get("parallax"):
            background = 1
            args += ["-loop", "1", "-framerate", str(fps), *input_args(resolve(assets[layers["background_id"]]))]
        filters = _framing_filters(clip, fps, width, height, shifts, offset, background)
        filters.append(_output_color(doc)[0])
        jpeg = run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", *args,
                    "-filter_complex_threads", "1", "-filter_complex", "[0:v]" + ",".join(filters) + "[preview]",
                    "-map", "[preview]", "-frames:v", "1", "-threads", "1", "-c:v", "mjpeg", "-f", "image2pipe", "-"], 20)
        if not jpeg:
            raise StudioError("找不到此位置的畫格，請改選較早的位置")
        return jpeg
    finally:
        _preview_slots.release()


def audio_tail(path, seconds):
    """Decode up to the last half second. Silence is valid for a deliberate fade."""
    from array import array

    window = min(.5, seconds)
    raw = run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1",
               "-ss", f"{seconds-window:.6f}", *input_args(path), "-t", f"{window:.6f}",
               "-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], 20)
    samples = array("h", raw)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples or len(samples) < (window - .08) * 8000:
        raise StudioError("片尾音軌解碼長度不足，請檢查音訊來源與裁切位置")
    peak = max(map(abs, samples))
    return {"decoded_ms": round(len(samples) / 8),
            "peak_dbfs": round(20 * math.log10(peak / 32768), 1) if peak else None}


def render(doc, assets, resolve, folder, *, formats=None, dimensions=None):
    """Render reviewed immutable edit once; outputs are published only after QC."""
    doc = migrate(doc)
    doc["captions"] = resolved_captions(doc)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    total = duration(doc)
    for aid in referenced_assets(doc):
        with Path(resolve(assets[aid])).open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != assets[aid]["sha256"]:
                raise StudioError("素材校驗失敗，請重新匯入")
    samples = {}
    for i, clip in enumerate(doc["clips"]):
        if i and clip.get("match_previous"):
            for j in (i-1, i):
                if j not in samples:
                    shot = doc["clips"][j]
                    asset = assets[shot["asset_id"]]
                    samples[j] = _shot_rgb(shot, asset, resolve(asset))
    results = []
    for fmt in formats or doc["formats"]:
        width, height = (dimensions or FORMATS)[fmt]
        work = folder / fmt
        work.mkdir(exist_ok=True)
        segments = []
        for i, c in enumerate(doc["clips"]):
            a, seconds = assets[c["asset_id"]], clip_duration(c, doc["fps"])
            source = resolve(a)
            args = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2"]
            if a["kind"] == "image":
                args += ["-loop", "1", "-framerate", str(doc["fps"])]
            args += input_args(source)
            voice=next((v for v in doc['voiceovers'] if v['clip_id']==c['id']),None)
            audio_index, audio_start, gain = 0,c['in'],c['gain_db']
            if voice:
                args += input_args(resolve(assets[voice['asset_id']]))
                audio_index,audio_start,gain=1,voice['offset']+c['in'],gain+voice['gain_db']
            elif not a["has_audio"]:
                args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                audio_index,audio_start=1,0
            filters = [f"trim=start={c['in']:.6f}:end={c['out']:.6f}", f"setpts=(PTS-STARTPTS)/{c['speed']:.8f}", f"fps={doc['fps']}"]
            shifts = _color_shift(samples[i-1], samples[i]) if i and c.get("match_previous") else None
            background = None
            if layers := c.get("parallax"):
                background = audio_index + 1
                args += ["-loop", "1", "-framerate", str(doc["fps"]), *input_args(resolve(assets[layers["background_id"]]))]
            filters.extend(_framing_filters(c, doc["fps"], width, height, shifts, background=background))
            af = [f"atrim=start={audio_start:.6f}:duration={c['out']-c['in']:.6f}", "asetpts=PTS-STARTPTS", tempo_filters(c["speed"]), f"volume={gain}dB", "aresample=48000", "aformat=channel_layouts=stereo", f"apad=whole_dur={seconds:.6f}", f"atrim=duration={seconds:.6f}"]
            if c["fade"]:
                fade = min(c["fade"], seconds / 2)
                for typ, start in (("in", 0), ("out", seconds - fade)):
                    filters.append(f"fade=t={typ}:st={start:.6f}:d={fade:.6f}")
                    af.append(f"afade=t={typ}:st={start:.6f}:d={fade:.6f}")
            target = work / f"segment-{i:03}.mp4"
            args += ["-filter_complex_threads", "1", "-filter_complex", f"[0:v]{','.join(filters)}[v];[{audio_index}:a]{','.join(af)}[a]", "-map", "[v]", "-map", "[a]", "-t", f"{seconds:.6f}", "-threads", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-map_metadata", "-1", str(target)]
            run(args, max(120, int(seconds * 15)))
            segments.append(target)
        (work / "concat.txt").write_text("".join(f"file '{p.name}'\n" for p in segments))
        srt, ass = subtitle_files(doc, width, height)
        (work / "captions.srt").write_text(srt, encoding="utf-8")
        (work / "captions.ass").write_text(ass, encoding="utf-8")
        args = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-f", "concat", "-safe", "1", "-i", "concat.txt"]
        filters, audio = [], "[0:a]"
        if doc["soundtrack"]:
            s = doc["soundtrack"]
            args += ["-stream_loop", "-1", *input_args(resolve(assets[s["asset_id"]]))]
            filters.append(f"[1:a]atrim=start={s['offset']}:duration={total},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={s['gain_db']}dB[bgm]")
            if s["duck"]:
                filters += ["[0:a]asplit=2[voice][key]", "[bgm][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=250[duck]", "[voice][duck]amix=inputs=2:duration=first:normalize=0[mix]"]
            else:
                filters.append("[0:a][bgm]amix=inputs=2:duration=first:normalize=0[mix]")
            audio = "[mix]"
        effect_labels = []
        for i, e in enumerate(doc["effects"]):
            index = i + 1 + bool(doc["soundtrack"])
            args += input_args(resolve(assets[e["asset_id"]]))
            filters.append(f"[{index}:a]atrim=start={e['offset']}:duration={e['duration']},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={e['gain_db']}dB,adelay={round(e['start']*1000)}:all=1,apad=whole_dur={total}[fx{i}]")
            effect_labels.append(f"[fx{i}]")
        if effect_labels:
            filters.append(audio + "".join(effect_labels) + f"amix=inputs={len(effect_labels)+1}:duration=first:normalize=0[effects]")
            audio = "[effects]"
        filters.append(audio + "loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
        picture = "[0:v]"
        for i, o in enumerate(doc["cutaways"]):
            a = assets[o["asset_id"]]
            if a["kind"] == "image":
                args += ["-loop", "1", "-framerate", str(doc["fps"])]
            args += input_args(resolve(a))
            index = 1 + bool(doc["soundtrack"]) + len(doc["effects"]) + i
            start = round(o["start"] * doc["fps"]) / doc["fps"]
            length = round(o["duration"] * doc["fps"]) / doc["fps"]
            fit = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2" if o["fit"] == "contain" else
                   f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}:(iw-ow)*{o['focus_x']}:(ih-oh)*{o['focus_y']}")
            filters.append(f"[{index}:v]trim=start={o['in']}:duration={length},setpts=PTS-STARTPTS+{start}/TB,{fit},setsar=1,fps={doc['fps']}[cut{i}]")
            filters.append(f"{picture}[cut{i}]overlay=eof_action=pass:repeatlast=0:enable='gte(t,{start})*lt(t,{start+length})'[pic{i}]")
            picture = f"[pic{i}]"
        color_filter, color_args = _output_color(doc)
        captions = doc["captions"] or doc.get("watermark") or any(c.get("chapter") for c in doc["clips"])
        filters.append(picture + ("ass=captions.ass," if captions else "") + color_filter + "[vout]")
        args += ["-filter_complex_threads", "1", "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "[aout]", "-t", str(total), "-threads", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", "-map_metadata", "-1", "output.mp4"]
        run(args, max(180, int(total * 15)), work)
        info = probe(work / "output.mp4")
        if abs(info["duration"] - total) > max(.25, total * .005) or info["width"] != width or info["height"] != height or not info["has_audio"]:
            raise StudioError("成片品質檢查未通過：長度、畫幅或音軌不符")
        run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-i", str(work / "output.mp4"), "-vf", f"fps={8 / total:.8f},scale=320:-2,tile=4x2", "-frames:v", "1", "-threads", "1", str(work / "contact.jpg")], 60)
        run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-ss", str(min(total / 3, max(0,total - .1))), "-i", str(work / "output.mp4"), "-frames:v", "1", "-vf", "scale=640:-2", "-threads", "1", str(work / "thumbnail.jpg")], 45)
        # Intermediate encodes are never exposed and need not occupy runtime storage.
        for p in segments:
            p.unlink()
        (work / "concat.txt").unlink()
        output = work / "output.mp4"
        with output.open("rb") as handle:
            sha = hashlib.file_digest(handle, "sha256").hexdigest()
        info["audio_tail"] = audio_tail(output, total)
        results.append({"format": fmt, **info, "sha256": sha, "bytes": output.stat().st_size})
    return {"outputs": results, "review": {"decision": "pending", "note": ""}, "publication": "not_published", "qc": "dimensions-duration-audio-pass"}
