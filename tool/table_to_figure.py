#!/usr/bin/env python3
'''
============================================================
LaTeX(파일) → PDF/PNG 변환 스크립트
============================================================

✅ 사용 예시

1) 순수 테이블 코드가 들어있는 파일(table.tex)을 PNG로 저장(여백 자동 크롭)
   python3 latex_to_image.py --in table.tex --format png --trim --margin 8

2) 완전한 LaTeX 문서(.tex)를 PDF로만 저장
   python3 latex_to_image.py --in full_doc.tex --format pdf

3) PDF와 PNG 둘 다 저장(고해상도 600dpi, 트림 민감도 높임)
   python3 latex_to_image.py --in table.tex --format both --dpi 600 --trim --threshold 245

4) 출력 파일 이름/경로 지정
   python3 latex_to_image.py --in table.tex --format png --out ./figs/quality_table

------------------------------------------------------------
💡 옵션 요약
  --in <path>         : 입력 .tex 파일 경로(필수)
  --out <path>        : 출력 파일 prefix(확장자 제외, 기본: 입력 파일명과 동일한 위치/이름)
  --format <pdf|png|both> : 저장 형식(기본: png)
  --dpi <int>         : PNG 변환 해상도(기본 400)
  --trim              : PNG 저장 시 흰 여백 자동 제거
  --threshold <0-255> : '흰색' 판정 밝기(기본 250; 낮출수록 덜 자름)
  --margin <px>       : 트림 후 바깥 여백(픽셀, 기본 5)
  --keep-temp         : 중간 파일(.aux/.log/.pdf/.tex 등) 보존
============================================================

필요 패키지:
  pip install pdf2image pillow numpy
  (LaTeX & Poppler)
  - Ubuntu/Debian: sudo apt install texlive-latex-base texlive-latex-extra texlive-fonts-recommended texlive-fonts-extra poppler-utils
  - macOS: brew install --cask mactex && brew install poppler
============================================================
'''

import os
import sys
import argparse
import subprocess
import tempfile
import shutil
from pathlib import Path

import numpy as np
from PIL import Image
from pdf2image import convert_from_path


STANDALONE_WRAPPER_PREFIX = r"""
\documentclass{standalone}
\usepackage{booktabs}
\usepackage{caption}
\usepackage{graphicx}
\usepackage{multirow}
\usepackage{array}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{adjustbox}
\begin{document}
"""

STANDALONE_WRAPPER_SUFFIX = r"""
\end{document}
"""


def read_and_wrap_tex(in_path: Path) -> str:
    """입력 .tex을 읽고, \documentclass 유무를 자동 감지하여 필요 시 standalone 래퍼로 감싼다."""
    src = in_path.read_text(encoding="utf-8")
    if r"\documentclass" in src:
        return src
    # 문서가 아니면 standalone로 감싸기
    return STANDALONE_WRAPPER_PREFIX + "\n" + src + "\n" + STANDALONE_WRAPPER_SUFFIX


def run_pdflatex(tex_path: Path, workdir: Path) -> Path:
    """pdflatex 컴파일 수행. 성공 시 PDF 경로 반환, 실패 시 종료."""
    cmd = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", str(tex_path.name)]
    proc = subprocess.run(cmd, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        print("❌ LaTeX compile error:\n" + proc.stdout)
        sys.exit(1)
    pdf_path = workdir / (tex_path.stem + ".pdf")
    if not pdf_path.exists():
        print("❌ PDF가 생성되지 않았습니다.")
        print(proc.stdout)
        sys.exit(1)
    return pdf_path


def trim_whitespace(img: Image.Image, threshold: int = 250, margin: int = 5) -> Image.Image:
    """흰 배경 기준 자동 크롭."""
    if img.mode != "RGB":
        img = img.convert("RGB")
    arr = np.asarray(img)
    white = (arr[...,0] >= threshold) & (arr[...,1] >= threshold) & (arr[...,2] >= threshold)
    content = ~white
    if not content.any():
        return img
    ys, xs = np.where(content)
    top, bottom = ys.min(), ys.max()
    left, right = xs.min(), xs.max()

    top = max(0, top - margin)
    left = max(0, left - margin)
    bottom = min(arr.shape[0] - 1, bottom + margin)
    right = min(arr.shape[1] - 1, right + margin)
    return img.crop((left, top, right + 1, bottom + 1))


def pdf_to_pngs(pdf_path: Path, out_prefix: Path, dpi: int, do_trim: bool, threshold: int, margin: int):
    """PDF를 PNG로 변환(다중 페이지 지원)."""
    images = convert_from_path(str(pdf_path), dpi=dpi)
    saved = []
    for i, img in enumerate(images, 1):
        if do_trim:
            img = trim_whitespace(img, threshold=threshold, margin=margin)
        out_png = out_prefix.with_suffix("")  # 확장자 제거
        out_png = Path(str(out_png) + (f"_page{i}" if len(images) > 1 else "") + ".png")
        img.save(str(out_png), "PNG")
        print(f"✅ Saved PNG: {out_png}")
        saved.append(out_png)
    return saved


def main():
    ap = argparse.ArgumentParser(description="Compile LaTeX file to PDF/PNG.")
    ap.add_argument("--in", dest="in_file", required=True, help="Input .tex file path (table only or full document).")
    ap.add_argument("--out", dest="out_prefix", default=None,
                    help="Output file prefix without extension. Default: same as input path (no extension).")
    ap.add_argument("--format", choices=["pdf", "png", "both"], default="png", help="Output format.")
    ap.add_argument("--dpi", type=int, default=400, help="PNG DPI (default: 400).")
    ap.add_argument("--trim", action="store_true", help="Auto-trim white margins for PNG.")
    ap.add_argument("--threshold", type=int, default=250, help="White threshold 0-255 (default: 250).")
    ap.add_argument("--margin", type=int, default=5, help="Extra margin (px) after trimming (default: 5).")
    ap.add_argument("--keep-temp", action="store_true", help="Keep intermediate files.")
    args = ap.parse_args()

    in_path = Path(args.in_file).expanduser().resolve()
    if not in_path.exists():
        print(f"❌ 입력 파일을 찾을 수 없습니다: {in_path}")
        sys.exit(1)

    # 출력 prefix 결정
    if args.out_prefix:
        out_prefix = Path(args.out_prefix).expanduser().resolve()
        out_prefix.parent.mkdir(parents=True, exist_ok=True)
    else:
        out_prefix = in_path.with_suffix("")

    # 작업용 임시 폴더
    workdir = Path(tempfile.mkdtemp(prefix="latex_to_img_"))
    try:
        # .tex 준비
        tex_content = read_and_wrap_tex(in_path)
        tex_path = workdir / "doc.tex"
        tex_path.write_text(tex_content, encoding="utf-8")

        # 컴파일
        print("🧩 Compiling LaTeX → PDF...")
        pdf_path = run_pdflatex(tex_path, workdir)

        # PDF 저장 선택 시
        if args.format in ("pdf", "both"):
            out_pdf = out_prefix.with_suffix(".pdf")
            shutil.copy2(pdf_path, out_pdf)
            print(f"✅ Saved PDF: {out_pdf}")

        # PNG 저장 선택 시
        if args.format in ("png", "both"):
            print("🎨 Converting PDF → PNG...")
            pdf_to_pngs(pdf_path, out_prefix, dpi=args.dpi,
                        do_trim=args.trim, threshold=args.threshold, margin=args.margin)

        if args.keep_temp:
            # 중간 산출물 복사
            for ext in [".aux", ".log", ".out", ".toc"]:
                p = workdir / ("doc" + ext)
                if p.exists():
                    shutil.copy2(p, out_prefix.parent / (out_prefix.stem + ext))

    finally:
        if not args.keep_temp:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
