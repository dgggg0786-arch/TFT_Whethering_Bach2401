#!/usr/bin/env python3
"""Build presentation PPTX following the Word report structure."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image, ImageDraw, ImageFilter
import os

BASE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(BASE, "figures")
OUT = os.path.join(BASE, "Thuyet_trinh_TFT_du_bao_chat_luong_khong_khi.pptx")

W, H = Inches(13.333), Inches(7.5)
TEAL = RGBColor(0x0E, 0x7C, 0x86)
DARK = RGBColor(0x13, 0x2B, 0x3A)
LIGHT = RGBColor(0xC7, 0xF2, 0xF7)  # cyan background
CYAN_CARD = RGBColor(0xE3, 0xFA, 0xFC)
CYAN_DEEP = RGBColor(0x9E, 0xE7, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREY = RGBColor(0x4A, 0x5A, 0x64)
ORANGE = RGBColor(0xE8, 0x8B, 0x2E)
GREEN = RGBColor(0x2E, 0x9E, 0x5B)
RED = RGBColor(0xC0, 0x39, 0x2B)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]
_n = [0]

def slide(bg=LIGHT):
    s = prs.slides.add_slide(BLANK)
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    r.fill.solid(); r.fill.fore_color.rgb = bg; r.line.fill.background()
    r.shadow.inherit = False
    _n[0] += 1
    return s

def notes(s, text):
    s.notes_slide.notes_text_frame.text = text

def txt(s, x, y, w, h, text, size=20, bold=False, color=DARK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = ln; p.alignment = align
        p.font.size = Pt(size); p.font.bold = bold
        p.font.color.rgb = color; p.font.name = FONT
        p.line_spacing = 1.05
    return tb

def bullets(s, x, y, w, h, items, size=20, gap=10, color=DARK):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap); p.line_spacing = 1.08
        r = p.add_run(); r.text = "▸ "; r.font.size = Pt(size)
        r.font.color.rgb = TEAL; r.font.bold = True; r.font.name = FONT
        # bold prefix before colon
        if ": " in it and len(it.split(": ")[0]) < 42:
            a, b = it.split(": ", 1)
            r2 = p.add_run(); r2.text = a + ": "; r2.font.size = Pt(size)
            r2.font.bold = True; r2.font.color.rgb = color; r2.font.name = FONT
            r3 = p.add_run(); r3.text = b; r3.font.size = Pt(size)
            r3.font.color.rgb = color; r3.font.name = FONT
        else:
            r2 = p.add_run(); r2.text = it; r2.font.size = Pt(size)
            r2.font.color.rgb = color; r2.font.name = FONT
    return tb

def _cyan_chart(path):
    """Tint near-white chart backgrounds cyan so no white panels remain."""
    base = os.path.basename(path)
    if not (base.startswith("fig") or base.startswith("app_html")):
        return path
    outdir = os.path.join(FIG, "cyan"); os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, base)
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out
    im = Image.open(path).convert("RGB")
    px = im.load(); bg = (0xC7, 0xF2, 0xF7)
    for yy in range(im.height):
        for xx in range(im.width):
            r, g, b = px[xx, yy]
            if r > 240 and g > 240 and b > 240:
                px[xx, yy] = bg
    im.save(out)
    return out

def img_fit(s, path, x, y, w, h, crop_fill=False):
    """Place image inside box; crop_fill=True fills box (crop), else contain."""
    path = _cyan_chart(path)
    iw, ih = Image.open(path).size
    box_ratio = w / h; img_ratio = iw / ih
    if crop_fill:
        pic = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
        if img_ratio > box_ratio:
            excess = 1 - box_ratio / img_ratio
            pic.crop_left = excess / 2; pic.crop_right = excess / 2
        else:
            excess = 1 - img_ratio / box_ratio
            pic.crop_top = excess / 2; pic.crop_bottom = excess / 2
        return pic
    if img_ratio > box_ratio:
        nw, nh = w, w / img_ratio
    else:
        nh, nw = h, h * img_ratio
    return s.shapes.add_picture(path, Inches(x + (w - nw) / 2), Inches(y + (h - nh) / 2), Inches(nw), Inches(nh))

def pipeline_tv_image():
    """Crop duplicate title/whitespace; add rounded border and soft shadow for TV."""
    src = _cyan_chart(os.path.join(FIG, "fig3_1_pipeline.png"))
    out = os.path.join(FIG, "cyan", "fig3_1_pipeline_tv.png")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    im = Image.open(src).convert("RGB").crop((40, 122, 2540, 1288))
    radius, pad = 44, 42
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    canvas = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad + 10, pad + 16, pad + im.width + 10, pad + im.height + 16),
        radius, fill=(19, 43, 58, 105))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    canvas.paste(im, (pad, pad), mask)
    ImageDraw.Draw(canvas).rounded_rectangle(
        (pad + 3, pad + 3, pad + im.width - 4, pad + im.height - 4),
        radius, outline=(14, 124, 134, 255), width=7)
    canvas.save(out)
    return out

def header(s, kicker, title, footer="Dự báo chất lượng không khí bằng TFT — Vũ Việt Bách · 101666", title_size=32):
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.14))
    bar.fill.solid(); bar.fill.fore_color.rgb = TEAL; bar.line.fill.background(); bar.shadow.inherit = False
    txt(s, 0.6, 0.32, 9, 0.4, kicker.upper(), 13, True, TEAL)
    txt(s, 0.6, 0.68, 12.1, 0.85, title, title_size, True, DARK)
    txt(s, 12.35, 7.02, 0.6, 0.35, str(_n[0]), 13, False, GREY, PP_ALIGN.RIGHT)
    txt(s, 0.6, 7.08, 9, 0.3, footer, 11, False, GREY)

def stat(s, x, y, w, value, label, color=TEAL, value_size=34, label_size=14, height=1.55):
    card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(height))
    card.fill.solid(); card.fill.fore_color.rgb = CYAN_CARD
    card.line.color.rgb = color; card.line.width = Pt(2); card.shadow.inherit = False
    txt(s, x + 0.15, y + 0.12, w - 0.3, 0.75, value, value_size, True, color, PP_ALIGN.CENTER)
    txt(s, x + 0.15, y + 0.92, w - 0.3, height - 1.0, label, label_size, False, GREY, PP_ALIGN.CENTER)

def divider(num, title, subtitle, photo, note):
    s = slide(DARK)
    img_fit(s, os.path.join(FIG, photo), 6.4, 0, 6.933, 7.5, crop_fill=True)
    txt(s, 0.7, 1.7, 5.4, 1.0, f"CHƯƠNG {num}", 22, True, ORANGE)
    txt(s, 0.7, 2.45, 5.5, 1.9, title, 40, True, WHITE)
    txt(s, 0.7, 4.6, 5.3, 1.4, subtitle, 18, False, RGBColor(0xC9, 0xD8, 0xDE))
    txt(s, 12.35, 7.02, 0.6, 0.35, str(_n[0]), 13, False, WHITE, PP_ALIGN.RIGHT)
    notes(s, note)
    return s

# ---------- 1 Cover ----------
s = slide(DARK)
img_fit(s, os.path.join(FIG, "photo_hanoi_panorama.jpg"), 0, 0, 13.333, 7.5, crop_fill=True)
ov = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(3.55), W, Inches(3.95))
ov.fill.solid(); ov.fill.fore_color.rgb = DARK; ov.line.fill.background(); ov.shadow.inherit = False
# transparency via xml
from pptx.oxml.ns import qn
solid = ov.fill._xPr.find(qn('a:solidFill'))
clr = solid.find(qn('a:srgbClr'))
alpha = clr.makeelement(qn('a:alpha'), {'val': '82000'})
clr.append(alpha)
txt(s, 0.8, 3.72, 11.7, 0.5, "BÁO CÁO BÀI TẬP LỚN  ·  HỌC PHẦN: KỸ THUẬT HỌC SÂU VÀ ỨNG DỤNG", 16, True, ORANGE)
txt(s, 0.8, 4.18, 11.9, 1.55, "Dự báo chất lượng không khí đa bước\nbằng Temporal Fusion Transformer", 40, True, WHITE)
txt(s, 0.8, 5.82, 11.7, 0.5, "Tại năm thành phố lớn của Việt Nam", 22, False, RGBColor(0xC9,0xD8,0xDE))
txt(s, 0.8, 6.38, 11.7, 0.42, "GVHD: TS. Nguyễn Hữu Tuân", 18, False, WHITE)
txt(s, 0.8, 6.82, 11.7, 0.42, "Sinh viên thực hiện: Vũ Việt Bách - 101666", 19, True, WHITE)
notes(s, "Giới thiệu đề tài, giảng viên hướng dẫn TS. Nguyễn Hữu Tuân và sinh viên Vũ Việt Bách. Bài toán: dự báo PM2.5, PM10, O3 theo giờ cho 72 giờ tới tại 5 thành phố lớn, quy đổi VN_AQI để cảnh báo sớm.")

# ---------- 2 Roadmap ----------
s = slide(); header(s, "Tổng quan", "Nội dung trình bày")
chapters = [
    ("1", "Giới thiệu bài toán", "Bối cảnh, mục tiêu, công cụ và công nghệ, phạm vi và chỉ tiêu"),
    ("2", "Phương pháp giải quyết bài toán", "Dữ liệu, VN_AQI, thuật toán TFT, mô hình so sánh"),
    ("3", "Xây dựng và kiểm thử", "Pipeline, ứng dụng, huấn luyện và kết quả đo được"),
    ("4", "Kết luận", "Kết quả đạt được, hạn chế và hướng phát triển"),
]
for i, (num, t, d) in enumerate(chapters):
    y = 1.95 + i * 1.22
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.9), Inches(y), Inches(0.85), Inches(0.85))
    c.fill.solid(); c.fill.fore_color.rgb = TEAL; c.line.fill.background(); c.shadow.inherit = False
    txt(s, 0.9, y + 0.14, 0.85, 0.6, num, 28, True, WHITE, PP_ALIGN.CENTER)
    txt(s, 2.1, y - 0.02, 10.2, 0.55, t, 26, True, DARK)
    txt(s, 2.1, y + 0.52, 10.2, 0.45, d, 17, False, GREY)
notes(s, "Bốn chương bám đúng cấu trúc báo cáo Word.")

# ---------- Chapter 1 ----------
divider(1, "Giới thiệu\nbài toán", "Vì sao cần dự báo chất lượng không khí trước 1–3 ngày?", "photo_ch1_hanoi_smog.jpg",
        "Ảnh Hà Nội trong sương bụi khái quát bài toán ô nhiễm đô thị.")

s = slide(); header(s, "Chương 1 · Đặt vấn đề", "Bài toán: cảnh báo sớm ô nhiễm 72 giờ tới")
bullets(s, 0.6, 1.85, 6.1, 4.6, [
    "Vấn đề: ô nhiễm bụi mịn biến động mạnh theo giờ, người dân chỉ biết khi đã xảy ra",
    "Mục đích: dự báo PM2.5, PM10, O3 từng giờ trong 72 giờ tới, quy đổi VN_AQI",
    "Người dùng: người dân, trường học, nhóm nhạy cảm chủ động đổi lịch ngoài trời",
    "Phạm vi: Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng, Cần Thơ — cấp thành phố đại diện",
], 20)
img_fit(s, os.path.join(FIG, "fig1_1_five_cities.png"), 6.95, 2.0, 5.9, 3.4)
txt(s, 6.95, 5.55, 5.9, 0.85, "AQI cuối dữ liệu: TP.HCM 64, Hà Nội 56 (Trung bình); Hải Phòng 41, Cần Thơ 34, Đà Nẵng 26 (Tốt) — mức nền khác nhau rõ theo đô thị", 14, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Nhấn mạnh mục đích cảnh báo sớm 1-3 ngày; 24h cho quyết định ngày mai, 48-72h cho kế hoạch trường học/sự kiện.")

s = slide(); header(s, "Chương 1 · Công cụ và công nghệ", "Công cụ và công nghệ sử dụng")
LOGO = os.path.join(FIG, "logos")
tools = [
    ("python.png", "Python", "Pipeline, train từng thuật toán"),
    (None, "Open-Meteo", "CAMS · ERA5 · Previous Runs"),
    ("pandas.png", "pandas", "Ghép, kiểm tra chuỗi giờ"),
    ("numpy.png", "NumPy", "Tính toán mảng số"),
    ("pytorch.png", "PyTorch", "Nền tảng học sâu"),
    (None, "PyTorch Forecasting", "Kiến trúc TFT, quantile"),
    ("lightning.png", "Lightning", "Huấn luyện, early stopping"),
    ("optuna.png", "Optuna", "Tìm siêu tham số"),
    (None, "statsmodels", "ARIMA so sánh"),
    (None, "Matplotlib", "Vẽ biểu đồ kết quả"),
    ("googlecolab.png", "Google Colab", "Huấn luyện GPU Tesla T4"),
    ("web", "HTML · CSS · JS · SVG", "Ứng dụng một tệp"),
]
abbr = {"Open-Meteo": "OM", "PyTorch Forecasting": "PF", "statsmodels": "SM",
        "Matplotlib": "MPL"}
cols, cw, ch, gx, gy, x0, y0 = 4, 2.94, 1.58, 0.13, 0.14, 0.6, 1.72
for i, (logo, name, role) in enumerate(tools):
    cx = x0 + (i % cols) * (cw + gx); cy = y0 + (i // cols) * (ch + gy)
    card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(cy), Inches(cw), Inches(ch))
    card.fill.solid(); card.fill.fore_color.rgb = CYAN_CARD
    card.line.color.rgb = TEAL; card.line.width = Pt(1.25); card.shadow.inherit = False
    if logo == "web":
        for j, lg in enumerate(["html5.png", "css.png", "javascript.png", "svg.png"]):
            img_fit(s, os.path.join(LOGO, lg), cx + 0.28 + j * 0.46, cy + 0.12, 0.42, 0.55)
    elif logo:
        img_fit(s, os.path.join(LOGO, logo), cx + cw/2 - 0.32, cy + 0.1, 0.64, 0.58)
    else:
        badge = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx + cw/2 - 0.42), Inches(cy + 0.12), Inches(0.84), Inches(0.54))
        badge.fill.solid(); badge.fill.fore_color.rgb = CYAN_DEEP
        badge.line.color.rgb = TEAL; badge.line.width = Pt(1); badge.shadow.inherit = False
        txt(s, cx + cw/2 - 0.42, cy + 0.2, 0.84, 0.4, abbr.get(name, "?"), 17, True, TEAL, PP_ALIGN.CENTER)
    txt(s, cx + 0.04, cy + 0.76, cw - 0.08, 0.36, name, 13.5 if len(name) > 16 else 15.5, True, DARK, PP_ALIGN.CENTER)
    txt(s, cx + 0.08, cy + 1.12, cw - 0.16, 0.42, role, 12, False, GREY, PP_ALIGN.CENTER)
notes(s, "Công cụ đúng với mã nguồn thật. Logo lấy từ Simple Icons (cdn.simpleicons.org) cho Python, pandas, NumPy, PyTorch, Lightning, Optuna, Google Colab, HTML5, CSS, JavaScript, SVG; Open-Meteo, PyTorch Forecasting, statsmodels và Matplotlib không có logo trong bộ này nên dùng ô chữ viết tắt. Chỉ số MAE, MAPE, VN_AQI tự cài đặt trong mã nguồn dùng chung.")

s = slide(); header(s, "Chương 1 · Yêu cầu kỹ thuật", "Chỉ tiêu đặt ra và thang chỉ số chất lượng không khí Việt Nam",
                    footer="Dự báo chất lượng không khí bằng Temporal Fusion Transformer — Vũ Việt Bách · 101666", title_size=27)
stat(s, 0.6, 1.75, 2.9, "24, 48, 72 giờ", "ba mốc dự báo chính", TEAL, value_size=24, label_size=14, height=1.85)
stat(s, 3.75, 1.75, 2.9, "≤ 15 µg/m³", "sai số tuyệt đối trung bình (MAE) của bụi mịn (PM2.5) ở mốc 24 giờ", GREEN, value_size=30, label_size=13, height=1.85)
stat(s, 6.9, 1.75, 2.9, "≤ 12%", "sai số phần trăm tuyệt đối trung bình (MAPE) ở mốc 24 giờ", ORANGE, value_size=32, label_size=13, height=1.85)
stat(s, 10.05, 1.75, 2.7, "3 chất", "bụi mịn (PM2.5), bụi (PM10) và khí ozone (O3)", TEAL, value_size=32, label_size=13, height=1.85)
# Thang chỉ số vẽ trực tiếp để toàn bộ chữ trên slide là tiếng Việt đầy đủ.
txt(s, 0.6, 3.82, 12.1, 0.42, "Thang mức chỉ số chất lượng không khí Việt Nam", 19, True, DARK, PP_ALIGN.CENTER)
_scale = [("Tốt\n0–50", 50, RGBColor(0x22, 0xC5, 0x5E), WHITE),
          ("Trung bình\n51–100", 50, RGBColor(0xE5, 0xB8, 0x00), DARK),
          ("Kém\n101–150", 50, RGBColor(0xF5, 0x73, 0x16), WHITE),
          ("Xấu\n151–200", 50, RGBColor(0xEF, 0x44, 0x44), WHITE),
          ("Rất xấu\n201–300", 100, RGBColor(0xA8, 0x55, 0xF7), WHITE),
          ("Nguy hại\n301–500", 200, RGBColor(0x7F, 0x1D, 0x1D), WHITE)]
_sx = 0.6
for _label, _span, _fill, _fg in _scale:
    _sw = 12.1 * _span / 500
    _seg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(_sx), Inches(4.32), Inches(_sw), Inches(1.18))
    _seg.fill.solid(); _seg.fill.fore_color.rgb = _fill
    _seg.line.color.rgb = LIGHT; _seg.line.width = Pt(1.5); _seg.shadow.inherit = False
    txt(s, _sx + 0.04, 4.58, _sw - 0.08, 0.7, _label, 15, True, _fg, PP_ALIGN.CENTER)
    _sx += _sw
txt(s, 0.6, 5.58, 12.1, 0.35, "Giá trị chỉ số chất lượng không khí Việt Nam", 13, False, GREY, PP_ALIGN.CENTER)
txt(s, 0.6, 6.05, 12.1, 0.55, "Mốc 101 bắt đầu mức Kém và mốc 151 bắt đầu mức Xấu: hai ngưỡng cảnh báo được đánh giá riêng ở chương 3", 16, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Hai chỉ tiêu kỹ thuật của đề bài: sai số tuyệt đối trung bình (MAE) của bụi mịn (PM2.5) không quá 15 microgam trên mét khối và sai số phần trăm tuyệt đối trung bình (MAPE) không quá 12 phần trăm ở mốc 24 giờ. Thang chỉ số chất lượng không khí Việt Nam: 0 đến 50 Tốt, 51 đến 100 Trung bình, 101 đến 150 Kém, 151 đến 200 Xấu, 201 đến 300 Rất xấu, 301 đến 500 Nguy hại. Ba chất dự báo là bụi mịn (PM2.5), bụi (PM10) và khí ozone (O3). Kết quả đạt hay chưa đạt trình bày ở chương 3 và chương 4.")

# ---------- Chapter 2 ----------
divider(2, "Phương pháp\ngiải quyết\nbài toán", "Dữ liệu một nguồn nhất quán, VN_AQI chuẩn Việt Nam và thuật toán TFT.", "photo_ch2_station.jpg",
        "Ảnh trạm quan trắc khái quát dữ liệu và phương pháp đo.")

s = slide(); header(s, "Chương 2 · Dữ liệu", "Dữ liệu Open-Meteo: 5 thành phố, 0% thiếu")
stat(s, 0.6, 1.75, 2.9, "128.180", "dòng dữ liệu theo giờ")
stat(s, 3.75, 1.75, 2.9, "19 trường", "ô nhiễm + thời tiết")
stat(s, 6.9, 1.75, 2.9, "11 cột fc_*", "dự báo thời tiết vào decoder", ORANGE)
stat(s, 10.05, 1.75, 2.7, "0%", "giá trị thiếu", GREEN)
bullets(s, 0.6, 3.65, 7.15, 3.2, [
    "Nguồn duy nhất Open-Meteo: CAMS cho chất ô nhiễm, ERA5 cho thời tiết, cùng tọa độ và múi giờ",
    "Khoảng thời gian 2024-01-21 đến 2026-12-24, liên tục từng giờ cho cả 5 thành phố",
    "Biến tương lai fc_* lấy từ dự báo previous_day3: đã biết trước 72 giờ nên không rò rỉ dữ liệu",
    "Giới hạn: dữ liệu lưới mô hình cấp thành phố, không phải trạm đo từng quận/huyện",
], 18, gap=8)
img_fit(s, os.path.join(FIG, "source_openmeteo_map.jpg"), 8.0, 3.55, 4.75, 2.85)
txt(s, 8.0, 6.45, 4.75, 0.5, "Bản đồ Open-Meteo Maps, lớp dữ liệu mô hình theo ô lưới", 12, False, GREY, PP_ALIGN.CENTER)
notes(s, "Ảnh là bản đồ Open-Meteo Maps chính thức, lớp màu phủ theo ô lưới mô hình với thang nhiệt độ 2 m từ -60 đến 50 °C và thanh thời gian theo giờ; đề tài trích chuỗi tại tọa độ 5 thành phố từ cùng nhà cung cấp. Trạm thật không đủ trường và không nhất quán giữa các thành phố nên chọn một nguồn lưới mô hình; 128.180 dòng, 19 trường, 11 cột fc_*, 0% thiếu. Nói rõ giới hạn cấp thành phố.")


s = slide(); header(s, "Chương 2 · Dữ liệu", "Thời tiết chi phối chất lượng không khí thế nào?")
img_fit(s, os.path.join(FIG, "fig2_3_weather.png"), 0.7, 1.6, 8.2, 4.75)
bullets(s, 9.2, 1.85, 3.55, 4.6, [
    "Gió mạnh khuếch tán và thổi loãng bụi",
    "Mưa rửa trôi hạt khỏi không khí",
    "Nắng mạnh thúc đẩy phản ứng tạo khí ozone",
    "Ẩm cao kèm lặng gió làm bụi tích tụ gần mặt đất",
], 18, gap=10)
txt(s, 0.6, 6.5, 12.1, 0.55, "Bốn cơ chế vật lý này là lý do dự báo gió, mưa, bức xạ và độ ẩm được đưa vào decoder, không chỉ dùng lịch sử nồng độ.", 16, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Sơ đồ bốn cơ chế: gió khuếch tán bụi, mưa rửa trôi hạt, nắng thúc đẩy quang hóa tạo ozone, ẩm cao và lặng gió làm bụi tích tụ. Đây là cơ sở đưa 11 cột dự báo thời tiết fc_* vào decoder của TFT.")

s = slide(); header(s, "Chương 2 · VN_AQI", "Xác định ô nhiễm ít hay nhiều bằng VN_AQI")
bullets(s, 0.6, 1.85, 6.3, 4.8, [
    "Chuẩn: Quyết định 1459/QĐ-TCMT của Tổng cục Môi trường",
    "Bụi PM2.5/PM10: nồng độ NowCast, trung bình có trọng số 12 giờ gần nhất",
    "Mỗi chất tính chỉ số riêng, VN_AQI chung là giá trị lớn nhất",
    "Chất đạt giá trị lớn nhất là chất gây ô nhiễm chính",
    "Ví dụ: PM2.5 NowCast 65 µg/m³ → chỉ số 125, mức Kém",
], 20)
img_fit(s, os.path.join(FIG, "source_qd1459_crop.png"), 7.35, 1.7, 5.35, 4.65)
txt(s, 7.35, 6.42, 5.35, 0.5, "Quyết định 1459/QĐ-TCMT ngày 12/11/2019", 12, False, GREY, PP_ALIGN.CENTER)
notes(s, "Ảnh chụp văn bản gốc Quyết định 1459/QĐ-TCMT ngày 12/11/2019 của Tổng cục Môi trường. VN_AQI dự báo từ 3 chất là cận dưới của chỉ số 6 chất, nhưng bụi mịn và ozone chiếm hơn 99% số giờ là chất chính trong lịch sử. Gió, mưa, ẩm và nắng chi phối mức ô nhiễm nên thời tiết là đầu vào bắt buộc.")

s = slide(); header(s, "Chương 2 · Thuật toán chính", "TFT hoạt động như thế nào?")
bullets(s, 0.6, 1.8, 12.1, 5.0, [
    "Temporal Fusion Transformer: mạng học sâu dự báo chuỗi thời gian đa biến, nhiều bước tương lai cùng lúc",
    "Ba nhóm biến: biến tĩnh của từng chuỗi, biến quá khứ đã quan sát, biến biết trước tương lai như thông tin lịch",
    "Variable Selection + cổng GLU: tự chọn biến quan trọng tại từng thời điểm, nén biến nhiễu xuống",
    "Static encoder tạo ngữ cảnh riêng cho từng chuỗi, nên một mô hình học chung được nhiều chuỗi",
    "LSTM encoder-decoder nhớ diễn biến cục bộ, self-attention nhìn lại toàn bộ quá khứ bắt phụ thuộc dài hạn",
    "Đầu ra phân vị q10/q50/q90 kèm khoảng bất định; giải thích được biến nào, thời điểm nào quan trọng",
], 20, gap=12)
notes(s, "Phần này giải thích TFT ở mức tổng quát cho dự báo chuỗi thời gian đa biến, chưa gắn vào bài toán cụ thể: ba nhóm biến tĩnh, quá khứ, biết trước tương lai; chọn biến; ngữ cảnh tĩnh; LSTM kết hợp self-attention; đầu ra phân vị và khả năng giải thích. Ứng dụng chung gồm dự báo nhu cầu bán lẻ, phụ tải điện, lưu lượng giao thông. Slide sau mới áp dụng vào đề tài.")

s = slide(); header(s, "Chương 2 · Thuật toán chính", "Cách TFT dự báo trong đề tài")
img_fit(s, os.path.join(FIG, "fig2_1_tft_architecture.png"), 0.7, 1.6, 11.9, 4.75)
txt(s, 0.6, 6.45, 12.1, 0.55, "168 giờ quá khứ + thời tiết 72 giờ tới → dự báo q10/q50/q90 cho PM2.5, PM10, O3 rồi quy đổi VN_AQI", 16, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Trái: 7 ngày quá khứ, thành phố nào, thời tiết 3 ngày tới. Giữa: TFT chọn biến, nhớ diễn biến, attention. Phải: 72 giờ tới với khoảng dao động và quy đổi VN_AQI.")

s = slide(); header(s, "Chương 2 · Cấu hình và giao thức", "Cấu hình TFT và cách chia dữ liệu")
rows = [
    ("Encoder / decoder", "168 giờ / 72 giờ"), ("Hidden size · attention heads", "16 · 2"),
    ("Dropout · learning rate", "0,264 · 0,00183"), ("Số tham số", "146.392"),
    ("Quantile", "0,1 · 0,5 · 0,9"), ("Early stopping", "patience 3, tối đa 15 epoch"),
]
y = 1.85
for k, v in rows:
    txt(s, 0.7, y, 4.3, 0.45, k, 19, True, DARK)
    txt(s, 5.1, y, 3.2, 0.45, v, 19, False, TEAL)
    y += 0.58
txt(s, 0.7, y + 0.15, 7.6, 0.9, "Siêu tham số do Optuna tìm trên validation, không chọn tay.", 17, False, GREY)
img_fit(s, os.path.join(FIG, "fig2_2_split.png"), 8.55, 2.1, 4.35, 2.6)
bullets(s, 8.55, 4.85, 4.35, 1.9, [
    "Chia theo thời gian, không xáo trộn",
    "Validation chọn mô hình, test chỉ đo cuối",
], 16, gap=6)
notes(s, "Bảng 2.2 rút gọn. Train tới 2025-06-30, validation 2025-07 đến 2025-12, test từ 2026-01-01.")

s = slide(); header(s, "Chương 2 · Mô hình so sánh", "So sánh với các mô hình khác")
bullets(s, 0.6, 1.8, 12.1, 5.0, [
    "LSTM: mạng bộ nhớ dài ngắn, cùng đầu vào 168 giờ, đầu ra trực tiếp 72 giờ cho 3 chất, đại diện hướng mạng hồi quy",
    "iTransformer: mô hình Transformer đảo chiều biến, đại diện hướng chú ý thuần, không dùng bộ nhớ hồi quy",
    "ARIMA: mô hình thống kê chuỗi thời gian cổ điển, dự báo riêng từng chất tại từng thành phố",
    "Persistence: giữ nguyên giá trị hiện tại cho tương lai, mốc tham chiếu đơn giản nhất phải vượt qua",
    "Seasonal naive: lấy giá trị cùng giờ của tuần trước, mốc tham chiếu theo chu kỳ tuần",
    "Cùng mốc đánh giá 24, 48, 72 giờ; cùng sai số tuyệt đối trung bình, sai số phần trăm tuyệt đối trung bình và chỉ số chất lượng không khí Việt Nam",
], 19, gap=10)
notes(s, "Slide này giới thiệu các mô hình dùng để so sánh với Temporal Fusion Transformer: LSTM đại diện mạng hồi quy, iTransformer đại diện hướng chú ý thuần, ARIMA là mô hình thống kê cổ điển, persistence và seasonal naive là hai mốc tham chiếu đơn giản. ARIMA dùng gốc dự báo thưa hơn và iTransformer dùng giao thức dữ liệu hẹp hơn, nên kết quả so sánh là đối chiếu xu hướng, đã ghi rõ trong báo cáo.")

# ---------- Chapter 3 ----------
divider(3, "Xây dựng và\nkiểm thử", "Pipeline hệ thống, ứng dụng kiểm tra dự báo ô nhiễm không khí và kết quả đo trên test.", "photo_ch3_phone_aqi.jpg",
        "Ảnh người dùng xem chỉ số trên điện thoại khái quát sản phẩm.")

s = slide(); header(s, "Chương 3", "Pipeline hệ thống")
# TV 16:9: maximize pipeline, rounded border + shadow baked into transparent PNG
s.shapes.add_picture(pipeline_tv_image(), Inches(0.86), Inches(1.34), Inches(11.62), Inches(5.62))
notes(s, "Đọc pipeline theo dòng dữ liệu: đầu vào là chuỗi giờ 5 thành phố từ Open-Meteo gồm 19 trường và dự báo thời tiết fc_*; tiền xử lý cắt cửa sổ 168 giờ vào kèm biến biết trước 72 giờ; TFT encoder-attention-decoder sinh nồng độ PM2.5, PM10, O3 cho 72 giờ ở q10/q50/q90; nồng độ quy đổi thành VN_AQI; ứng dụng hiển thị mức, cảnh báo và khuyến nghị. Decoder chỉ nhận lịch và dự báo thời tiết previous_day3 đã biết trước, không nhận quan trắc tương lai.")

s = slide(); header(s, "Chương 3 · Ứng dụng", "Ứng dụng kiểm tra dự báo ô nhiễm không khí")
img_fit(s, os.path.join(FIG, "app_html_overview.png"), 0.6, 1.62, 7.6, 4.9)
bullets(s, 8.5, 1.85, 4.3, 4.8, [
    "Hôm nay thế nào",
    "Dự báo 3 ngày",
    "Lúc nào cần chú ý",
    "Nên làm gì",
    "Chọn giờ ra ngoài",
    "So sánh 5 thành phố",
    "Vì sao vậy + hỏi đáp phụ",
], 19, gap=8)
txt(s, 0.6, 6.7, 12.1, 0.45, "Topbar AQI: Hà Nội 56 · Hải Phòng 41 · Đà Nẵng 26 · TP.HCM 64 · Cần Thơ 34", 15, True, TEAL, PP_ALIGN.CENTER)
notes(s, "6 chức năng chính cộng chatbot phụ chỉ trả lời từ số liệu dự báo, từ chối quận/huyện và chẩn đoán. Sidebar chức năng, chọn thành phố ở topbar, trang About chứa số liệu model.")

s = slide(); header(s, "Chương 3 · Huấn luyện", "Optuna tìm cấu hình, early stopping chống overfit")
img_fit(s, os.path.join(FIG, "fig3_2_optuna.png"), 0.5, 1.65, 6.15, 4.05)
img_fit(s, os.path.join(FIG, "fig3_3_val_loss.png"), 6.75, 1.65, 6.15, 4.05)
txt(s, 0.6, 5.82, 12.1, 0.95, "Optuna: trial 2 có validation loss thấp nhất 25,56, kém nhất 30,75, chênh 5,19 nên cấu hình nhỏ, dropout 0,264 được chọn.\nLoss theo epoch: validation loss thấp nhất 27,40 ở epoch 0, tăng lên 30,91 ở epoch 3 trong khi train loss giảm, dấu hiệu overfit; dừng sớm giữ epoch 0.", 15, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Validation loss là lỗi trên tập kiểm định dùng để chọn cấu hình và điểm dừng, không dùng để cập nhật trọng số. Optuna chạy 8 trial, trial 2 tốt nhất 25,56. Huấn luyện cuối train loss giảm 24,76 xuống 19,36 ở epoch 2 trong khi validation loss không giảm theo, best epoch 0 và early stopping patience 3 dừng ở epoch 3. Kết luận: mô hình học nhanh rồi overfit vì chỉ có 5 chuỗi thành phố.")

s = slide(); header(s, "Chương 3 · Giải thích mô hình", "Mô hình chú ý vào các giờ gần nhất, biến thời tiết quan trọng nhất", title_size=27)
img_fit(s, os.path.join(FIG, "fig3_4_attention.png"), 0.5, 1.75, 6.15, 4.3)
img_fit(s, os.path.join(FIG, "fig3_5_importance.png"), 6.75, 1.75, 6.15, 4.3)
txt(s, 0.6, 6.2, 12.1, 0.7, "Attention giờ 167 đạt 0,0180, cao nhất · encoder: thứ trong tuần 14,99%, PM2.5 14,21% · decoder: hướng gió dự báo 11,10%", 17, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Variable importance là mức mô hình dùng biến, không tự chứng minh nhân quả.")

s = slide(); header(s, "Chương 3 · Kết quả kiểm thử", "Mô hình chú ý vào các giờ gần nhất, biến thời tiết quan trọng nhất", title_size=27)
txt(s, 0.6, 1.60, 12.1, 0.4, "Kết quả kiểm thử: so sánh sai số tuyệt đối trung bình giữa các mô hình, TFT tốt nhất trên tập kiểm thử", 16, True, TEAL, PP_ALIGN.CENTER)
img_fit(s, os.path.join(FIG, "fig3_6_model_mae.png"), 1.1, 2.02, 11.1, 3.10)
stat(s, 2.2, 5.22, 2.9, "14,28", "TFT test MAE", height=1.35)
stat(s, 5.35, 5.22, 2.9, "15,61", "LSTM validation MAE", ORANGE, height=1.35)
stat(s, 8.5, 5.22, 2.9, "24,51", "ARIMA test MAE", GREY, height=1.35)
txt(s, 0.6, 6.72, 12.1, 0.35, "Nồng độ là bài toán hồi quy nên độ chính xác đo bằng MAE/MAPE, không dùng accuracy phân loại.", 15, True, TEAL, PP_ALIGN.CENTER)
notes(s, "MAE trung bình Hà Nội và TP.HCM, 3 chất, 3 mốc. Validation LSTM 15,61 nhỉnh hơn TFT 15,78; test TFT 14,28 tốt nhất, LSTM 15,69, iTransformer 18,62, ARIMA 24,51. Vì đầu ra nồng độ là số liên tục, accuracy phân loại không áp dụng; MAE cho sai số tuyệt đối, MAPE cho sai số phần trăm.")

s = slide(); header(s, "Chương 3 · Kết quả kiểm thử", "PM2.5 ở 24 giờ so với chỉ tiêu")
img_fit(s, os.path.join(FIG, "fig3_7_pm25_models.png"), 0.9, 1.6, 11.5, 4.35)
bullets(s, 0.9, 5.98, 11.6, 1.0, [
    "MAE ≤ 15 đạt ở TP.HCM mọi mô hình (7,78–10,51) và Hà Nội với LSTM 14,79; TFT Hà Nội 15,29, vượt ngưỡng 0,29",
    "MAPE ≤ 12% chưa đạt ở mọi mô hình: thấp nhất 27,59% tại TP.HCM và 36,59% tại Hà Nội",
 ], 17, gap=2)
notes(s, "Nói thẳng MAPE chưa đạt; phân tích oracle cho thấy ngay cả biết trước toàn bộ tương lai, Hà Nội vẫn khoảng 17,8% nên đây là giới hạn bài toán ở mốc 24h theo giờ.")


s = slide(); header(s, "Chương 3 · Kết quả kiểm thử", "Sai số bụi mịn tăng theo mốc dự báo")
img_fit(s, os.path.join(FIG, "fig3_8_horizon.png"), 0.9, 1.6, 8.4, 4.5)
bullets(s, 9.6, 1.85, 3.15, 4.6, [
    "Hà Nội TFT: 15,29 → 15,46 → 15,61",
    "Hà Nội LSTM: 14,79 → 15,59 → 16,17",
    "TP.HCM TFT: 8,52 → 8,73",
    "TP.HCM LSTM: 7,78 → 8,47",
], 17, gap=10)
txt(s, 0.6, 6.3, 12.1, 0.75, "Sai số tăng khi dự báo xa hơn ở cả hai thành phố; LSTM tốt hơn ở 24 giờ, TFT vượt lên ở mốc 48 và 72 giờ tại Hà Nội.", 16, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Sai số tuyệt đối trung bình bụi mịn theo mốc 24, 48, 72 giờ. Hà Nội TFT tăng 15,29 lên 15,61, LSTM tăng nhanh hơn 14,79 lên 16,17 nên TFT tốt hơn ở hai mốc xa. TP.HCM TFT 8,52 lên 8,73, LSTM 7,78 lên 8,47 và giữ lợi thế cả ba mốc.")

s = slide(); header(s, "Chương 3 · Kiểm thử cảnh báo", "Cảnh báo VN_AQI và forecast 72 giờ")
img_fit(s, os.path.join(FIG, "fig3_9_vnaqi.png"), 0.5, 1.7, 6.15, 4.35)
img_fit(s, os.path.join(FIG, "fig3_10_forecast.png"), 6.75, 1.7, 6.15, 4.35)
txt(s, 0.6, 6.08, 12.1, 0.95, "Accuracy ở đây là đúng mức VN_AQI: TFT đạt 59,34%; recall cảnh báo Kém trở lên 52,51%, Xấu trở lên 22,64%.\nForecast 72 giờ: Hà Nội đỉnh 164, mức Xấu; TP.HCM đỉnh 78, mức Trung bình.", 16, True, TEAL, PP_ALIGN.CENTER)
notes(s, "Accuracy chỉ tính sau khi quy đổi nồng độ thành mức VN_AQI rời rạc. Đúng mức 59,34% nghĩa là khoảng 6 trên 10 trường hợp dự báo đúng thang Tốt/Trung bình/Kém/Xấu. Recall 52,51% ở ngưỡng 101 và 22,64% ở ngưỡng 151 cho thấy cảnh báo còn bỏ sót, chưa đủ tin cậy vận hành; TFT vẫn bắt đợt Xấu tốt hơn LSTM.")

s = slide(); header(s, "Chương 3 · Validation, loss và độ chính xác", "Cảnh báo VN_AQI và forecast 72 giờ")
txt(s, 0.6, 1.42, 12.1, 0.4, "Đọc kết quả huấn luyện và kiểm thử: tách rõ validation loss, sai số nồng độ và accuracy mức cảnh báo", 16, True, TEAL, PP_ALIGN.CENTER)
img_fit(s, os.path.join(FIG, "fig3_3_val_loss.png"), 0.5, 1.9, 6.0, 3.35)
img_fit(s, os.path.join(FIG, "fig3_9_vnaqi.png"), 6.85, 1.9, 6.0, 3.35)
bullets(s, 0.65, 5.38, 12.0, 1.55, [
    "Validation loss: thấp nhất 27,40 ở epoch 0; tăng sau đó nên early stopping giữ bản epoch 0, quá khớp chưa hết",
    "Độ chính xác nồng độ: bài toán hồi quy dùng MAE 14,28 trên test và MAPE, không dùng accuracy phân loại",
    "Accuracy mức cảnh báo: đúng mức VN_AQI 59,34%, recall ≥101 là 52,51% và ≥151 là 22,64%",
], 16, gap=3)
notes(s, "Ba khái niệm không trộn lẫn: validation loss chọn cấu hình và điểm dừng; MAE/MAPE đo sai số nồng độ liên tục; accuracy và recall chỉ đo mức VN_AQI sau quy đổi. Kết luận chung: TFT tốt nhất trên test theo MAE, nhưng validation loss cho thấy quá khớp và recall cảnh báo Xấu còn thấp.")

# ---------- Chapter 4 ----------
divider(4, "Kết luận", "Đạt được gì, còn thiếu gì và hướng đi tiếp theo.", "photo_ch4_running.jpg",
        "Ảnh chạy bộ buổi sáng khái quát mục tiêu không khí sạch.")

s = slide(); header(s, "Chương 4 · Kết quả đạt được", "Kết luận: hệ thống hoàn chỉnh, lỗi giảm rõ")
bullets(s, 0.6, 1.85, 7.3, 4.9, [
    "Dữ liệu: 5 thành phố, 19 trường, 0% thiếu, một nguồn nhất quán",
    "Mô hình: TFT test MAE 14,28, tốt nhất trong các mô hình so sánh",
    "Chỉ tiêu MAE PM2.5: đạt ở TP.HCM và Hà Nội với LSTM 14,79; TFT Hà Nội 15,29",
    "Ứng dụng: 6 chức năng cảnh báo + hỏi đáp, minh họa từng thành phố",
    "Giải thích: attention và mức quan trọng của biến có bằng chứng",
], 20, gap=12)
img_fit(s, os.path.join(FIG, "fig3_8_horizon.png"), 8.15, 2.0, 4.65, 3.6)
txt(s, 8.15, 5.75, 4.65, 0.6, "Hà Nội TFT 15,29 → 15,61, TP.HCM 8,52 → 8,73 khi mốc dự báo 24 → 72 giờ", 14, False, GREY, PP_ALIGN.CENTER)
notes(s, "Tổng kết kết quả mô hình và ứng dụng.")

s = slide(); header(s, "Chương 4 · Hạn chế và hướng phát triển", "Thiếu sót còn lại và hướng đi tiếp")
bullets(s, 0.6, 1.85, 6.6, 4.9, [
    "MAPE ≤ 12% chưa đạt: giới hạn của dự báo theo giờ ở mốc 24h, chấp nhận là thiếu sót bài toán",
    "Quá khớp chưa hết: best epoch 0, dữ liệu chỉ 5 chuỗi thành phố",
    "Chưa thời gian thực: forecast tính từ mốc dữ liệu cuối, cấp thành phố đại diện",
    "Hướng tới: dữ liệu trạm thật bổ sung, cập nhật trực tuyến, ensemble TFT + LSTM, cảnh báo theo ngưỡng cá nhân",
], 20, gap=12)
img_fit(s, os.path.join(FIG, "fig4_1_future.png"), 7.45, 1.95, 5.3, 3.9)
notes(s, "Thẳng thắn về MAPE và quá khớp; hướng phát triển dữ liệu trạm, thời gian thực, ensemble căn chỉnh gốc dự báo.")

# ---------- Thanks ----------
s = slide()
txt(s, 0.6, 3.25, 12.13, 0.9, "Cảm ơn thầy cô và các bạn đã lắng nghe", 36, True, DARK, PP_ALIGN.CENTER)
notes(s, "Nguồn ảnh: maps.open-meteo.com; vea.mae.gov.vn; chi tiết từng hình trong phần Tài liệu tham khảo cuối báo cáo. Kết thúc, mời câu hỏi. Chuẩn bị trả lời: VN_AQI tính thế nào, vì sao MAPE chưa đạt, vì sao chọn TFT, chống rò rỉ dữ liệu ra sao.")
prs.save(OUT)
print("slides:", len(prs.slides.__iter__.__self__._sldIdLst), "saved:", OUT)
