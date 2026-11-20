"""
Print-ready ChArUco board for the calibration tooling (src/vnav_calib.py), A3 landscape, 100 % scale.
Output: calib/board/charuco_7x5_50mm_A3.pdf (+ PNG preview). Print at 100 % (no fit-to-page).
The page carries a 100 mm check line and the board geometry, so the printed scale can be verified.
"""
import os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import vnav_calib as c

DPI = 300
PX_PER_MM = DPI / 25.4
PAGE_MM = (420.0, 297.0)                       # A3 landscape
PAGE_PX = (round(PAGE_MM[0] * PX_PER_MM), round(PAGE_MM[1] * PX_PER_MM))
OUT_DIR = os.path.expanduser("~/vnav/calib/board")
os.makedirs(OUT_DIR, exist_ok=True)

board = c.make_board()
bw_mm = c.BOARD_SPEC["squares_x"] * c.BOARD_SPEC["square_mm"]      # 350
bh_mm = c.BOARD_SPEC["squares_y"] * c.BOARD_SPEC["square_mm"]      # 250
bw_px, bh_px = round(bw_mm * PX_PER_MM), round(bh_mm * PX_PER_MM)
art = board.generateImage((bw_px, bh_px), marginSize=0, borderBits=1)

canvas = np.full((PAGE_PX[1], PAGE_PX[0]), 255, np.uint8)
x0 = round((PAGE_MM[0] - bw_mm) / 2 * PX_PER_MM)
y0 = round(20 * PX_PER_MM)                     # board 20 mm from top, leaves room below for check line + text
canvas[y0:y0 + bh_px, x0:x0 + bw_px] = art
img = Image.fromarray(canvas).convert("L")
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", round(3.5 * PX_PER_MM))
    small = ImageFont.truetype("DejaVuSans.ttf", round(2.6 * PX_PER_MM))
except OSError:
    font = small = ImageFont.load_default()
# 100 mm check line, bottom-left, with end ticks
ly = PAGE_PX[1] - round(40 * PX_PER_MM)
lx = round(20 * PX_PER_MM)
d.line([(lx, ly), (lx + round(100 * PX_PER_MM), ly)], fill=0, width=max(2, round(0.6 * PX_PER_MM)))
for xx in (lx, lx + round(100 * PX_PER_MM)):
    d.line([(xx, ly - round(3 * PX_PER_MM)), (xx, ly + round(3 * PX_PER_MM))], fill=0, width=max(2, round(0.6 * PX_PER_MM)))
d.text((lx, ly + round(4 * PX_PER_MM)), "CHECK: this line must measure exactly 100 mm", fill=0, font=small)
d.text((lx, ly + round(10 * PX_PER_MM)),
       f"ChArUco 7x5, squares {c.BOARD_SPEC['square_mm']:.0f} mm, markers {c.BOARD_SPEC['marker_mm']:.0f} mm, {c.BOARD_SPEC['dictionary']}. "
       "Print at 100 % (no fit-to-page). Board outer size 350 x 250 mm.", fill=0, font=small)
d.text((lx, ly + round(16 * PX_PER_MM)),
       "Printed on A3 landscape. Mount flat on rigid, flat backing (e.g. 3 mm foam board or aluminium). Do not bend.", fill=0, font=small)

pdf = os.path.join(OUT_DIR, "charuco_7x5_50mm_A3.pdf")
img.save(pdf, "PDF", resolution=DPI)
img.save(os.path.join(OUT_DIR, "charuco_7x5_50mm_A3_preview.png"), dpi=(DPI, DPI))
print("written:", pdf, "page px", PAGE_PX, "board px", (bw_px, bh_px), "check line px", round(100 * PX_PER_MM))
