'''
============================================================
PDF → PNG 변환 스크립트 (with optional whitespace trimming)
============================================================

✅ 실행 예시

1) 기본 변환 (PDF 원래 크기 유지)
   python3 pdf_to_png.py "/mnt/shinseong/project_page/project_page/static/images_ours/compare_recon_mingi_ver3 2.pdf"

2) 여백 제거 + 약간의 마진(10px) 남기기
   python3 pdf_to_png.py "/mnt/shinseong/project_page/project_page/static/images_ours/compare_recon_mingi_ver3 2.pdf" \
      --trim --margin 10

3) 연한 회색까지도 흰색으로 간주해 과감히 자르기
   python3 pdf_to_png.py "/mnt/shinseong/project_page/project_page/static/images_ours/compare_recon_mingi_ver3 2.pdf" \
      --trim --threshold 240

4) 고해상도(600dpi) + 트림
   python3 pdf_to_png.py "/mnt/shinseong/project_page/project_page/static/images_ours/compare_recon_mingi_ver3 2.pdf" \
      --dpi 600 --trim


------------------------------------------------------------
💡 옵션 요약
  --dpi <int>         : 해상도 조정 (기본 300)
  --scale <float>     : 배율 조정 (기본 1.0)
  --trim              : 하얀 여백 자동 제거
  --threshold <0-255> : 흰색으로 간주할 밝기 기준 (기본 250)
  --margin <px>       : 잘라낸 뒤 남길 여백 (기본 0)

------------------------------------------------------------
🔧 사전 설치
  pip install pdf2image pillow numpy
  sudo apt install poppler-utils   # (Ubuntu/Debian)
  brew install poppler             # (macOS)
============================================================
'''
# pdf_to_png.py
import os
import sys
import argparse
import numpy as np
from pdf2image import convert_from_path
from PIL import Image

def trim_whitespace(img: Image.Image, threshold: int = 250, margin: int = 0) -> Image.Image:
    """
    흰 배경 기준 자동 크롭.
    threshold: 0~255. 클수록 더 많은 영역을 '흰색'으로 간주(=더 과감히 자름)
    margin: 잘라낸 뒤 바깥쪽으로 추가할 여백(픽셀)
    """
    if img.mode != "RGB":
        img = img.convert("RGB")
    arr = np.asarray(img)
    # 흰색으로 간주할 마스크: 모든 채널이 threshold 이상인 픽셀
    white_mask = (arr[:, :, 0] >= threshold) & (arr[:, :, 1] >= threshold) & (arr[:, :, 2] >= threshold)
    # 내용(비-흰색) 마스크
    content_mask = ~white_mask

    if not content_mask.any():
        # 전부 흰색이면 원본 반환
        return img

    ys, xs = np.where(content_mask)
    top, bottom = ys.min(), ys.max()
    left, right = xs.min(), xs.max()

    # margin 적용
    top = max(0, top - margin)
    left = max(0, left - margin)
    bottom = min(arr.shape[0] - 1, bottom + margin)
    right = min(arr.shape[1] - 1, right + margin)

    return img.crop((left, top, right + 1, bottom + 1))

def pdf_to_png(pdf_path: str, dpi: int = 300, scale: float = 1.0,
               trim: bool = False, threshold: int = 250, margin: int = 0):
    if not os.path.isfile(pdf_path):
        print(f"❌ File not found: {pdf_path}")
        sys.exit(1)

    pdf_dir = os.path.dirname(pdf_path)
    pdf_name = os.path.splitext(os.path.basename(pdf_path))[0]

    # 렌더링
    try:
        images = convert_from_path(pdf_path, dpi=int(dpi * scale))
    except Exception as e:
        print(f"⚠️ Error while converting PDF: {e}")
        sys.exit(1)

    for i, img in enumerate(images):
        if trim:
            img = trim_whitespace(img, threshold=threshold, margin=margin)
        out_path = os.path.join(pdf_dir, f"{pdf_name}_page{i+1}.png")
        img.save(out_path, "PNG")
        print(f"✅ Saved: {out_path}")

def parse_args():
    p = argparse.ArgumentParser(description="Convert PDF pages to PNG, with optional whitespace trimming.")
    p.add_argument("pdf_path", help="Path to the PDF file.")
    p.add_argument("--dpi", type=int, default=300, help="Render DPI (default: 300).")
    p.add_argument("--scale", type=float, default=1.0, help="Scale factor (default: 1.0).")
    p.add_argument("--trim", action="store_true", help="Auto-trim white margins.")
    p.add_argument("--threshold", type=int, default=250, help="White threshold 0-255 (default: 250).")
    p.add_argument("--margin", type=int, default=0, help="Extra margin (px) after trimming (default: 0).")
    return p.parse_args()

if __name__ == "__main__":
    args = parse_args()
    pdf_to_png(
        pdf_path=args.pdf_path,
        dpi=args.dpi,
        scale=args.scale,
        trim=args.trim,
        threshold=args.threshold,
        margin=args.margin
    )
