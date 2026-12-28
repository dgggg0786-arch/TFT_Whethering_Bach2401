#!/usr/bin/env python3
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
FIG=ROOT/'report'/'figures'
TEMPLATE=Path('/home/hatch/workspace/user/files/Bao_cao_PPE_Detection__1___1.docx')
OUT=ROOT/'report'/'Bao_cao_TFT_du_bao_chat_luong_khong_khi.docx'
TITLE='Dự báo chất lượng không khí đa bước bằng Temporal Fusion Transformer tại năm thành phố lớn của Việt Nam'
doc=Document(str(TEMPLATE))
# clear body, keep styles/sections
body=doc.element.body
for child in list(body):
    if child.tag.endswith('sectPr'): continue
    body.remove(child)
# Table of figures/tables entries use this Word style when their TOC fields update.
for _n in ['Table of Figures','table of figures']:
    if _n not in doc.styles:
        doc.styles.add_style(_n, 1)

def sync_toc_ppr(pPr):
    # Explicit zero indents: python-docx omits left=0, and Word then
    # reintroduces its built-in toc 2/toc 3 level indentation on update.
    for tag in ['w:tabs','w:spacing','w:ind','w:jc']:
        for e in pPr.findall(qn(tag)): pPr.remove(e)
    tabs=OxmlElement('w:tabs'); tab=OxmlElement('w:tab')
    tab.set(qn('w:val'),'right'); tab.set(qn('w:leader'),'dot'); tab.set(qn('w:pos'),'9071')
    tabs.append(tab); pPr.append(tabs)
    sp=OxmlElement('w:spacing')
    sp.set(qn('w:before'),'60'); sp.set(qn('w:after'),'0')
    sp.set(qn('w:line'),'264'); sp.set(qn('w:lineRule'),'auto'); pPr.append(sp)
    ind=OxmlElement('w:ind')
    ind.set(qn('w:left'),'0'); ind.set(qn('w:firstLine'),'0'); pPr.append(ind)
    jc=OxmlElement('w:jc'); jc.set(qn('w:val'),'left'); pPr.append(jc)
# normalize styles: template TNR13, line1.1; spacing before 6pt after 0 (0.6/0 interpretation), first indent .5cm body
for name in ['Normal','Heading 1','Heading 2','Heading 3','Caption','toc 1','toc 2','toc 3','Table of Figures','table of figures']:
    if name in doc.styles:
        st=doc.styles[name]; pf=st.paragraph_format
        pf.space_before=Pt(6); pf.space_after=Pt(0); pf.line_spacing=1.1
        st.font.name='Times New Roman'
        if name=='Normal': st.font.size=Pt(13); pf.first_line_indent=Cm(0.5); pf.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
        if name=='Caption': st.font.size=Pt(13); st.font.bold=True; st.font.italic=True; pf.first_line_indent=Cm(0); pf.alignment=WD_ALIGN_PARAGRAPH.CENTER
        if name.startswith('Heading'):
            st.font.bold=True; st.font.color.rgb=RGBColor(0,0,0); pf.first_line_indent=Cm(0)
            st.font.size=Pt(14 if name=='Heading 1' else 13)
            pf.alignment=WD_ALIGN_PARAGRAPH.CENTER if name=='Heading 1' else WD_ALIGN_PARAGRAPH.LEFT
        if name.startswith('toc') or name.lower()=='table of figures':
            # TOC/list entries are flush left at every level: no chapter-based
            # indentation and no first-line indent. Hierarchy is shown by
            # font size and weight instead.
            st.font.size=Pt({'toc 1':16,'toc 2':14,'toc 3':13,'Table of Figures':14,'table of figures':14}[name])
            st.font.bold=name in ('toc 1','toc 2')
            pf.first_line_indent=Cm(0); pf.left_indent=Cm(0)
            pf.alignment=WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before=Pt(3); pf.space_after=Pt(0); pf.line_spacing=1.1
            sync_toc_ppr(st.element.get_or_add_pPr())

def fmt(p,first=0.5,align=WD_ALIGN_PARAGRAPH.JUSTIFY,before=6,after=0,line=1.1):
    pf=p.paragraph_format; pf.first_line_indent=Cm(first); pf.left_indent=Cm(0); pf.space_before=Pt(before); pf.space_after=Pt(after); pf.line_spacing=line; p.alignment=align; return p
def para(text='',style='Normal',bold=False,italic=False,size=13,align=WD_ALIGN_PARAGRAPH.JUSTIFY,first=0.5):
    p=doc.add_paragraph(style=style); fmt(p,first=first,align=align)
    if text:
        r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(size); r.bold=bold; r.italic=italic
    return p
def heading(text,level=1,page_break=True):
    p=doc.add_paragraph(style=f'Heading {level}'); fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER if level==1 else WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.left_indent=Cm(0.5 if level==3 else 0)
    p.paragraph_format.keep_with_next=True
    if page_break and level==1 and text not in ('DANH MỤC BẢNG BIỂU','NGUỒN ẢNH MINH HỌA'):
        p.paragraph_format.page_break_before=True
    r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(14 if level==1 else 13); r.bold=True
    return p
def bullet(text):
    return para('- '+text)
def caption(text):
    p=doc.add_paragraph(style='Caption'); fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER)
    r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(13); r.bold=True; r.italic=True
    label='Hình' if text.startswith('Hình') else ('Bảng' if text.startswith('Bảng') else None)
    if label:
        fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),f' SEQ {label} \\* ARABIC ')
        fr=OxmlElement('w:r'); rpr=OxmlElement('w:rPr'); van=OxmlElement('w:vanish'); rpr.append(van); fr.append(rpr)
        t=OxmlElement('w:t'); t.text=''; fr.append(t); fld.append(fr); p._p.append(fld)
    return p
def figure(file,cap,width=15.5):
    p=doc.add_paragraph(); fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER)
    p.add_run().add_picture(str(FIG/file),width=Cm(width))
    caption(cap)
def table(cap,headers,rows,widths=None):
    caption(cap)
    t=doc.add_table(rows=1,cols=len(headers)); t.style='Normal Table'; t.alignment=WD_TABLE_ALIGNMENT.CENTER
    tblPr=t._tbl.tblPr; borders=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement(f'w:{edge}'); e.set(qn('w:val'),'single'); e.set(qn('w:sz'),'6'); e.set(qn('w:space'),'0'); e.set(qn('w:color'),'000000'); borders.append(e)
    tblPr.append(borders)
    for i,h in enumerate(headers):
        c=t.rows[0].cells[i]; c.text=''
        p=c.paragraphs[0]; fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER)
        r=p.add_run(h); r.bold=True; r.font.name='Times New Roman'; r.font.size=Pt(12)
    for row in rows:
        cells=t.add_row().cells
        for i,val in enumerate(row):
            cells[i].text=''; p=cells[i].paragraphs[0]; fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER if i>0 else WD_ALIGN_PARAGRAPH.LEFT)
            r=p.add_run(str(val)); r.font.name='Times New Roman'; r.font.size=Pt(12)
    return t

def _fld_char(kind):
    r=OxmlElement('w:r'); fc=OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'),kind); r.append(fc); return r
def _instr(text):
    r=OxmlElement('w:r'); it=OxmlElement('w:instrText'); it.set(qn('xml:space'),'preserve'); it.text=text; r.append(it); return r
def field_list(entries,instr,style_for_level):
    """entries: list of (text,level). Real Word field with static fallback result inside."""
    paras=[]
    for entry in entries:
        text,lvl=entry[0],entry[1]; page=entry[2] if len(entry)>2 else None
        style_name=style_for_level(lvl)
        size={'toc 1':16,'toc 2':14,'toc 3':13,'Table of Figures':14}[style_name]
        bold=style_name in ('toc 1','toc 2')
        p=doc.add_paragraph(style=style_name)
        fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.LEFT,before=3,after=0,line=1.1)
        p.paragraph_format.left_indent=Cm(0)
        # right tab with dot leader for page numbers after Word updates field
        sync_toc_ppr(p._p.get_or_add_pPr())
        r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(size); r.bold=bold
        if page is not None:
            r=p.add_run(f'\t{page}'); r.font.name='Times New Roman'; r.font.size=Pt(size); r.bold=bold
        paras.append(p)
    if paras:
        first=paras[0]._p
        # insert begin/instr/separate before first run
        first.insert(1,_fld_char('separate')); first.insert(1,_instr(instr)); first.insert(1,_fld_char('begin'))
        paras[-1]._p.append(_fld_char('end'))
    return paras
# ask Word to update fields on open
try:
    settings=doc.settings.element
    upd=OxmlElement('w:updateFields'); upd.set(qn('w:val'),'true'); settings.append(upd)
except Exception:
    pass
def pagebreak(): doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

# COVER — bố cục theo bìa mẫu Bao_Cao_Bai_Tap_Lon.docx: khung viền đôi
# trang đầu, trường/khoa 20pt, dòng -----***-----, logo VMU lớn,
# báo cáo/học phần 20pt, Đề tài gạch chân, tên đề tài in hoa 16pt,
# GVHD/sinh viên đậm nghiêng 16pt, Hải Phòng, 2026 đậm nghiêng cuối trang.
# Thông tin giữ của đề tài TFT; lề 3-2-2-2 và giãn dòng 1.1 giữ nguyên.
def cover_para(text='',bold=True,italic=False,underline=False,size=14,align=WD_ALIGN_PARAGRAPH.CENTER,before=0,after=0,line=1.1,left=0):
    p=para('',bold=bold,italic=italic,size=size,align=align,first=0)
    if text:
        r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(size)
        r.bold=bold; r.italic=italic; r.underline=underline
    pf=p.paragraph_format
    pf.space_before=Pt(before); pf.space_after=Pt(after); pf.line_spacing=line; pf.left_indent=Cm(left)
    return p
cover_para('TRƯỜNG ĐẠI HỌC HÀNG HẢI VIỆT NAM',size=20)
cover_para('KHOA CÔNG NGHỆ THÔNG TIN',size=20)
cover_para('-----***-----',size=13,after=6)
p=doc.add_paragraph(); fmt(p,first=0,align=WD_ALIGN_PARAGRAPH.CENTER,before=0,after=0,line=1.1)
p.add_run().add_picture(str(FIG/'cover_logo_vmu.jpg'),width=Cm(5.67),height=Cm(5.59))
cover_para('BÁO CÁO BÀI TẬP LỚN',size=20,before=42)
cover_para('HỌC PHẦN “KỸ THUẬT HỌC SÂU VÀ ỨNG DỤNG”',size=20,after=28)
cover_para('Đề tài:',size=16,underline=True)
cover_para(TITLE.upper(),size=16,after=28)
_gv=cover_para('GVHD:\tTS. Nguyễn Hữu Tuân',size=16,italic=True,align=WD_ALIGN_PARAGRAPH.LEFT,left=1.4)
_gv.paragraph_format.tab_stops.add_tab_stop(Cm(7.2))
_sv=cover_para('Sinh viên thực hiện:\tVũ Việt Bách - 101666',size=16,italic=True,align=WD_ALIGN_PARAGRAPH.LEFT,left=1.4)
_sv.paragraph_format.tab_stops.add_tab_stop(Cm(7.2))
cover_para('Hải Phòng, 2026',size=14,italic=True,before=150)

# Cover is its own section so the sample frame stays on the cover only;
# TOC/lists form the next front-matter section (lower-roman from ii).
def end_cover_section():
    from copy import deepcopy
    p=doc.add_paragraph(); fmt(p,first=0,before=0,after=0,line=1)
    sect=deepcopy(doc.sections[0]._sectPr)
    for tag in ('w:type','w:pgNumType','w:headerReference','w:footerReference','w:pgBorders','w:titlePg'):
        for el in sect.findall(qn(tag)): sect.remove(el)
    typ=OxmlElement('w:type'); typ.set(qn('w:val'),'nextPage'); sect.insert(0,typ)
    pg=OxmlElement('w:pgNumType'); pg.set(qn('w:fmt'),'lowerRoman'); pg.set(qn('w:start'),'1')
    borders=OxmlElement('w:pgBorders')
    borders.set(qn('w:zOrder'),'back'); borders.set(qn('w:display'),'firstPage')
    for edge,val,space in [('top','thinThickSmallGap','1'),('left','thinThickSmallGap','4'),
                           ('bottom','thickThinSmallGap','1'),('right','thickThinSmallGap','4')]:
        e=OxmlElement(f'w:{edge}'); e.set(qn('w:val'),val); e.set(qn('w:sz'),'24')
        e.set(qn('w:space'),space); e.set(qn('w:color'),'auto'); borders.append(e)
    at=len(sect)
    for i,ch in enumerate(sect):
        if ch.tag in (qn('w:cols'),qn('w:docGrid')): at=i; break
    sect.insert(at,pg); sect.insert(at+1,borders); sect.insert(at+2,OxmlElement('w:titlePg'))
    p._p.get_or_add_pPr().append(sect)
end_cover_section()

# TOC: real Word field with fallback entries mirroring Heading 1/2/3 structure
heading('MỤC LỤC',1,page_break=False)
toc=[('MỤC LỤC', 1, 'ii'), ('DANH MỤC HÌNH ẢNH', 1, 'v'), ('DANH MỤC BẢNG BIỂU', 1, 'vi'), ('CHƯƠNG 1. GIỚI THIỆU BÀI TOÁN', 1, 1), ('I. Đặt vấn đề', 2, 1), ('1. Bối cảnh ô nhiễm đô thị', 3, 1), ('2. Phạm vi năm thành phố', 3, 2), ('II. Mục tiêu và nhiệm vụ', 2, 2), ('1. Mục tiêu tổng quát', 3, 2), ('2. Nhiệm vụ cụ thể', 3, 2), ('III. Công cụ và công nghệ sử dụng', 2, 2), ('1. Công cụ dữ liệu và huấn luyện mô hình', 3, 2), ('2. Công cụ xây dựng ứng dụng', 3, 3), ('IV. Phạm vi và yêu cầu kỹ thuật', 2, 4), ('1. Phạm vi dự báo', 3, 4), ('2. Chỉ tiêu kỹ thuật', 3, 4), ('V. Tổng quan dữ liệu và giải pháp', 2, 4), ('1. Nguồn dữ liệu', 3, 4), ('2. Thang VN_AQI và mốc cảnh báo', 3, 4), ('CHƯƠNG 2. PHƯƠNG PHÁP GIẢI QUYẾT BÀI TOÁN', 1, 6), ('I. Dữ liệu và tiền xử lý', 2, 7), ('1. Nguồn và trường dữ liệu', 3, 7), ('2. Dự báo thời tiết previous_day3', 3, 7), ('II. Chỉ số VN_AQI và NowCast', 2, 8), ('1. Cách tính NowCast', 3, 8), ('III. Mô hình Temporal Fusion Transformer', 2, 9), ('1. Khái niệm, kiến trúc và cấu hình TFT', 3, 9), ('IV. Tối ưu siêu tham số và chống quá khớp', 2, 13), ('1. Tìm siêu tham số bằng Optuna và early stopping', 3, 13), ('V. Các mô hình so sánh', 2, 13), ('1. Mô hình học sâu', 3, 13), ('2. Mô hình thống kê và mốc tham chiếu', 3, 13), ('VI. Giao thức đánh giá', 2, 13), ('1. Chia dữ liệu theo thời gian', 3, 13), ('2. Chỉ số đánh giá', 3, 13), ('CHƯƠNG 3. XÂY DỰNG VÀ KIỂM THỬ', 1, 14), ('I. Pipeline hệ thống', 2, 14), ('1. Luồng xử lý tổng thể', 3, 14), ('2. Chống rò rỉ dữ liệu', 3, 15), ('II. Cài đặt chương trình và ứng dụng', 2, 15), ('1. Cấu trúc mã nguồn', 3, 15), ('2. Giao diện ứng dụng', 3, 16), ('III. Quá trình huấn luyện', 2, 16), ('1. Thiết lập huấn luyện chính thức', 3, 16), ('2. Tìm siêu tham số bằng Optuna', 3, 17), ('3. Loss và early stopping', 3, 17), ('4. Attention', 3, 18), ('5. Mức quan trọng của biến', 3, 18), ('IV. Kết quả kiểm thử và so sánh mô hình', 2, 19), ('1. MAE validation và test', 3, 19), ('2. PM2.5 tại mốc 24 giờ', 3, 19), ('3. Sai số theo mốc dự báo', 3, 20), ('V. Kiểm thử cảnh báo VN_AQI và ứng dụng', 2, 21), ('1. Cảnh báo VN_AQI', 3, 21), ('2. Forecast 72 giờ', 3, 21), ('3. Kiểm thử ứng dụng', 3, 22), ('VI. Phân tích hạn chế', 2, 22), ('1. Hạn chế dữ liệu và chỉ tiêu', 3, 22), ('2. Hạn chế vận hành và so sánh', 3, 22), ('CHƯƠNG 4. KẾT LUẬN', 1, 23), ('I. Kết quả đạt được', 2, 23), ('1. Kết quả mô hình', 3, 23), ('2. Kết quả ứng dụng', 3, 23), ('II. Hạn chế', 2, 23), ('1. Chỉ tiêu MAPE', 3, 23), ('2. Dữ liệu và vận hành', 3, 24), ('III. Hướng phát triển', 2, 24), ('1. Dữ liệu và cập nhật thời gian thực', 3, 24), ('2. Mô hình và cảnh báo', 3, 24), ('3. Tổng kết', 3, 24), ('TÀI LIỆU THAM KHẢO', 1, 25)]
field_list(toc,' TOC \\o "1-3" \\h \\z \\u ',lambda lvl:f'toc {lvl}')
heading('DANH MỤC HÌNH ẢNH',1)
figs=['Hình 1.1: Hà Nội trong lớp sương bụi ô nhiễm','Hình 1.2: Năm thành phố trong phạm vi đề tài','Hình 1.3: Thang mức chất lượng không khí VN_AQI','Hình 2.1: Trạm quan trắc chất lượng không khí','Hình 2.2: Ảnh hưởng của thời tiết tới chất lượng không khí','Hình 2.3: Bản đồ Open-Meteo Maps','Hình 2.4: Quyết định 1459/QĐ-TCMT về VN_AQI','Hình 2.5: Cách TFT dự báo chất lượng không khí trong đề tài','Hình 2.6: Chia dữ liệu theo thời gian','Hình 3.1: Người dùng xem AQI trên điện thoại','Hình 3.2: Pipeline từ đầu vào dữ liệu đến đầu ra cảnh báo','Hình 3.3: Ảnh chụp trực tiếp ứng dụng kiểm tra dự báo ô nhiễm không khí','Hình 3.4: Kết quả tìm siêu tham số bằng Optuna','Hình 3.5: Loss huấn luyện và kiểm định của TFT','Hình 3.6: Attention của TFT','Hình 3.7: Mức quan trọng của biến đầu vào','Hình 3.8: So sánh MAE giữa các mô hình','Hình 3.9: MAE và MAPE PM2.5 mốc 24 giờ','Hình 3.10: Sai số PM2.5 theo mốc dự báo','Hình 3.11: Chất lượng cảnh báo VN_AQI','Hình 3.12: Dự báo VN_AQI 72 giờ','Hình 4.1: Chạy bộ trong công viên xanh']
field_list([(f,1,pg) for f,pg in zip(figs,[1, 1, 4, 6, 6, 7, 9, 12, 13, 14, 14, 16, 17, 17, 18, 18, 19, 20, 20, 21, 22, 23])],' TOC \\c "Hình" \\h \\z ',lambda lvl:'Table of Figures')
heading('DANH MỤC BẢNG BIỂU',1)
tabs=['Bảng 1.1: Công cụ và công nghệ sử dụng','Bảng 1.2: Yêu cầu và chỉ tiêu kỹ thuật','Bảng 2.1: Nhóm trường dữ liệu đầu vào','Bảng 2.2: Cấu hình TFT','Bảng 3.1: Cấu trúc mã nguồn','Bảng 3.2: Kết quả MAE validation và test','Bảng 3.3: Kết quả PM2.5 mốc 24 giờ','Bảng 3.4: Kết quả cảnh báo VN_AQI']
field_list([(f,1,pg) for f,pg in zip(tabs,[3, 4, 7, 12, 15, 19, 19, 21])],' TOC \\c "Bảng" \\h \\z ',lambda lvl:'Table of Figures')

# CHAPTER 1
# Front matter (cover/TOC/lists) is its own section with hidden lower-roman
# numbering; the body section restarts Arabic page numbering at Chapter 1.
def start_body_section():
    from copy import deepcopy
    p=doc.add_paragraph()
    fmt(p,first=0,before=0,after=0,line=1)
    front=deepcopy(doc.sections[0]._sectPr)
    for tag in ('w:type','w:pgNumType','w:headerReference','w:footerReference','w:pgBorders','w:titlePg'):
        for el in front.findall(qn(tag)): front.remove(el)
    typ=OxmlElement('w:type'); typ.set(qn('w:val'),'nextPage'); front.insert(0,typ)
    # Cover section is page i, so TOC/lists continue at ii.
    pg=OxmlElement('w:pgNumType'); pg.set(qn('w:fmt'),'lowerRoman'); pg.set(qn('w:start'),'2')
    at=len(front)
    for i,ch in enumerate(front):
        if ch.tag in (qn('w:cols'),qn('w:titlePg'),qn('w:docGrid')): at=i; break
    front.insert(at,pg)
    p._p.get_or_add_pPr().append(front)
start_body_section()
heading('CHƯƠNG 1. GIỚI THIỆU BÀI TOÁN',1,page_break=False)
figure('photo_ch1_hanoi_smog.jpg','Hình 1.1: Hà Nội trong lớp sương bụi ô nhiễm',15)
para('Hình 1.1 cho thấy các tòa nhà cao tầng bị che mờ bởi lớp bụi, đúng bối cảnh chương này đặt ra: người dân cần biết trước mức ô nhiễm để chủ động khẩu trang, lịch học và hoạt động ngoài trời thay vì chỉ phản ứng khi trời đã mù bụi.')
figure('fig1_1_five_cities.png','Hình 1.2: Năm thành phố trong phạm vi đề tài và AQI tại mốc cuối dữ liệu')
para('Tại mốc cuối dữ liệu 24/12/2026 23:00, AQI của TP.HCM là 64 và Hà Nội là 56, cùng thuộc mức Trung bình; Hải Phòng 41, Cần Thơ 34 và Đà Nẵng 26 thuộc mức Tốt. Chênh lệch 38 điểm giữa TP.HCM và Đà Nẵng cho thấy mức nền ô nhiễm khác nhau rõ rệt theo đô thị, vì vậy mô hình cần biến tĩnh thành phố để không áp cùng một quy luật cho mọi nơi.')
heading('I. Đặt vấn đề',2)
heading('1. Bối cảnh ô nhiễm đô thị',3)
para('Ô nhiễm không khí tại các đô thị lớn của Việt Nam thay đổi mạnh theo giờ do giao thông, hoạt động công nghiệp, điều kiện gió, mưa, độ ẩm và hiện tượng nghịch nhiệt. Nếu chỉ biết nồng độ chất ô nhiễm tại thời điểm hiện tại, người dân và nhà trường gần như không có thời gian chuẩn bị cho các hoạt động ngoài trời trong ngày hôm sau. Bài toán đặt ra là dự báo trước nồng độ bụi mịn PM2.5, bụi PM10 và khí ozone O3 trong 72 giờ tới, sau đó quy đổi thành chỉ số VN_AQI để cảnh báo sớm theo từng giờ.')
heading('2. Phạm vi năm thành phố',3)
para('Đề tài lựa chọn năm thành phố lớn gồm Hà Nội, Thành phố Hồ Chí Minh, Đà Nẵng, Hải Phòng và Cần Thơ. Đây là các đô thị đại diện cho ba miền, có điều kiện khí hậu và mức ô nhiễm khác nhau, đồng thời giúp mô hình học được đặc trưng riêng của từng thành phố thay vì chỉ học trên một hoặc hai chuỗi thời gian.')
heading('II. Mục tiêu và nhiệm vụ',2)
heading('1. Mục tiêu tổng quát',3)
para('Mục tiêu tổng quát của đề tài là xây dựng hệ thống học sâu dự báo chất lượng không khí đa bước, đánh giá trung thực so với các mô hình khác và đưa kết quả vào ứng dụng kiểm tra dự báo ô nhiễm không khí dễ hiểu cho người dùng phổ thông. Các nhiệm vụ cụ thể gồm:')
heading('2. Nhiệm vụ cụ thể',3)
for t in ['Thu thập chuỗi dữ liệu theo giờ nhất quán cho năm thành phố từ một nhà cung cấp duy nhất.','Xây dựng mô hình Temporal Fusion Transformer nhận 168 giờ quá khứ và dự báo 72 giờ tương lai.','Đưa dự báo thời tiết tương lai vào decoder dưới dạng biến biết trước, không dùng quan trắc tương lai thật.','So sánh TFT với LSTM, iTransformer, ARIMA, persistence và seasonal naive.','Tính VN_AQI dự báo, đánh giá khả năng cảnh báo và giải thích mô hình bằng attention, variable importance.','Xây dựng ứng dụng có tổng quan, dự báo ba ngày, cảnh báo, khuyến nghị, chọn giờ ra ngoài, so sánh thành phố, giải thích và hỏi đáp.']:
    bullet(t)
heading('III. Công cụ và công nghệ sử dụng',2)
heading('1. Công cụ dữ liệu và huấn luyện mô hình',3)
para('Toàn bộ hệ thống được cài đặt bằng Python, mỗi thuật toán một tệp huấn luyện riêng và một điểm vào duy nhất để tải dữ liệu, huấn luyện, lập báo cáo thống kê và sinh ứng dụng. Dữ liệu được lấy qua Open-Meteo API từ ba dịch vụ của cùng một nhà cung cấp: Air Quality API dựa trên mô hình CAMS cho chất ô nhiễm, Historical Weather API dựa trên ERA5 cho thời tiết quá khứ và Previous Runs API cho dự báo thời tiết previous_day3 đưa vào decoder. pandas và NumPy đảm nhiệm đọc, ghép và kiểm tra chuỗi thời gian theo giờ; PyTorch là nền học sâu cho TFT, LSTM và iTransformer; PyTorch Forecasting cung cấp kiến trúc Temporal Fusion Transformer, cấu trúc TimeSeriesDataSet và hàm mất mát phân vị; Lightning quản lý vòng lặp huấn luyện, early stopping và lưu checkpoint; Optuna tìm siêu tham số tự động theo lỗi kiểm định; statsmodels cài đặt mô hình ARIMA so sánh; Matplotlib vẽ các biểu đồ kết quả và giải thích mô hình. Việc huấn luyện TFT và LSTM được chạy trên Google Colab với GPU Tesla T4, còn mã nguồn vẫn chạy được trên máy cá nhân cho các bước tải dữ liệu, đánh giá và sinh ứng dụng.')
table('Bảng 1.1: Công cụ và công nghệ sử dụng',['Công cụ / công nghệ','Vai trò trong đề tài'],[
['Python','Ngôn ngữ cài đặt toàn bộ pipeline, mỗi thuật toán một tệp train'],
['Open-Meteo API (CAMS, ERA5, Previous Runs)','Nguồn dữ liệu duy nhất: chất ô nhiễm, thời tiết quá khứ, dự báo thời tiết previous_day3'],
['pandas, NumPy','Đọc, ghép, kiểm tra và biến đổi chuỗi thời gian theo giờ'],
['PyTorch','Nền học sâu cho TFT, LSTM và iTransformer'],
['PyTorch Forecasting','Kiến trúc TFT, TimeSeriesDataSet, mất mát phân vị, giải thích biến và attention'],
['Lightning','Vòng lặp huấn luyện, early stopping, lưu checkpoint tốt nhất'],
['Optuna','Tìm siêu tham số tự động theo lỗi trên tập kiểm định'],
['statsmodels','Mô hình ARIMA làm mốc so sánh thống kê'],
['Matplotlib','Vẽ biểu đồ kết quả, attention và mức quan trọng của biến'],
['Google Colab (GPU Tesla T4)','Môi trường huấn luyện TFT và LSTM'],
['HTML, CSS, JavaScript, SVG','Ứng dụng kiểm tra dự báo một tệp, biểu đồ và minh họa vẽ trực tiếp']])
heading('2. Công cụ xây dựng ứng dụng',3)
para('Ứng dụng kiểm tra dự báo ô nhiễm không khí được xây dựng bằng HTML, CSS và JavaScript thuần trong một tệp duy nhất, biểu đồ và hình minh họa từng thành phố vẽ bằng SVG ngay trong tệp nên mở được ngoại tuyến, không phụ thuộc thư viện hay máy chủ.')
heading('IV. Phạm vi và yêu cầu kỹ thuật',2)
heading('1. Phạm vi dự báo',3)
para('Phạm vi dự báo là giá trị đại diện cấp thành phố, không phải dự báo theo quận, huyện hay vị trí cá nhân. Dữ liệu là dữ liệu lưới mô hình của Open-Meteo, không phải số đo chính thức tại trạm quan trắc. Hai chỉ tiêu kỹ thuật ban đầu là MAPE tại mốc 24 giờ không vượt quá 12% và MAE của PM2.5 không vượt quá 15 µg/m³. Kết quả thực nghiệm cho thấy chỉ tiêu MAE đạt được trong nhiều trường hợp, còn MAPE 12% chưa đạt ở bất kỳ mô hình nào; đây được ghi nhận là thiếu sót của bài toán thay vì thay đổi định nghĩa để ép đạt chỉ tiêu.')
heading('2. Chỉ tiêu kỹ thuật',3)
table('Bảng 1.2: Yêu cầu và chỉ tiêu kỹ thuật',['Hạng mục','Yêu cầu'],[
['Thành phố','Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng, Cần Thơ'],
['Biến dự báo','PM2.5, PM10, O3 theo giờ'],
['Cửa sổ vào/ra','168 giờ quá khứ, 72 giờ tương lai'],
['Mốc đánh giá','24, 48 và 72 giờ'],
['Chỉ tiêu PM2.5 24 giờ','MAE ≤ 15 µg/m³; MAPE ≤ 12%'],
['Đầu ra ứng dụng','VN_AQI, mức cảnh báo, khoảng q10–q90, khuyến nghị']])
heading('V. Tổng quan dữ liệu và giải pháp',2)
heading('1. Nguồn dữ liệu',3)
para('Dữ liệu lấy từ Open-Meteo, gồm Air Quality API dựa trên mô hình CAMS, Historical Weather API dựa trên ERA5 và Previous Runs API cho dự báo thời tiết đã phát hành trước. Khoảng dữ liệu hiệu dụng từ 21/01/2024 đến 24/12/2026, mỗi thành phố có 25.636 dòng theo giờ, tổng cộng 128.180 dòng. Mỗi mẫu có 19 trường đo chính và 11 cột dự báo thời tiết fc_* đưa vào decoder.')
heading('2. Thang VN_AQI và mốc cảnh báo',3)
figure('fig1_2_aqi_scale.png','Hình 1.3: Thang mức chất lượng không khí VN_AQI')
para('Thang VN_AQI cho thấy chỉ số càng cao thì mức rủi ro càng lớn, trong đó mốc 101 là điểm bắt đầu mức Kém và mốc 151 là điểm bắt đầu mức Xấu. Vì vậy, ngoài sai số nồng độ, báo cáo còn đánh giá riêng khả năng phát hiện hai mốc cảnh báo này.')

# CHAPTER 2
heading('CHƯƠNG 2. PHƯƠNG PHÁP GIẢI QUYẾT BÀI TOÁN',1)
figure('photo_ch2_station.jpg','Hình 2.1: Trạm quan trắc chất lượng không khí và cảm biến thời tiết',15)
para('Hình 2.1 khái quát chương phương pháp: muốn dự báo đúng phải có chuỗi số đo chất ô nhiễm và thời tiết liên tục, nhất quán. Đề tài dùng dữ liệu lưới Open-Meteo thay cho trạm mặt đất, nhưng vẫn giữ nguyên nguyên tắc đo theo giờ và ghép các biến theo cùng mốc thời gian.')
figure('fig2_3_weather.png','Hình 2.2: Ảnh hưởng của thời tiết tới chất lượng không khí')
para('Bốn cơ chế trong sơ đồ giải thích vì sao thời tiết là đầu vào bắt buộc: gió mạnh khuếch tán và thổi loãng bụi, mưa rửa trôi hạt khỏi không khí, nắng mạnh thúc đẩy phản ứng quang hóa tạo ozone, còn ẩm cao kèm lặng gió làm bụi tích tụ gần mặt đất. Đây là cơ sở vật lý để đưa dự báo gió, mưa, bức xạ và độ ẩm vào decoder thay vì chỉ dùng lịch sử nồng độ.')
heading('I. Dữ liệu và tiền xử lý',2)
heading('1. Nguồn và trường dữ liệu',3)
para('Nguyên tắc dữ liệu của đề tài là một nguồn duy nhất, cùng tọa độ, cùng múi giờ Asia/Ho_Chi_Minh và chuỗi giờ liên tục. Chín biến ô nhiễm và khí quyển gồm PM2.5, PM10, O3, NO2, SO2, CO, bụi dust, độ sâu quang học aerosol và chỉ số UV. Mười biến khí tượng gồm nhiệt độ, độ ẩm tương đối, điểm sương, áp suất bề mặt, độ che phủ mây, tốc độ gió, hướng gió, gió giật, lượng mưa và bức xạ mặt trời. Hướng gió được mã hóa thành sin và cos để tránh đứt gãy giữa 0 độ và 360 độ.')
figure('source_openmeteo_map.jpg','Hình 2.3: Bản đồ Open-Meteo Maps',15)
para('Bản đồ Open-Meteo Maps cho thấy dữ liệu của nhà cung cấp được tổ chức theo ô lưới không gian: lớp màu phủ liên tục trên bản đồ, thang màu bên trái chạy từ -60 đến 50 °C đối với biến nhiệt độ 2 m trong ảnh, và thanh thời gian phía dưới cho phép chuyển giữa các mốc giờ. Đề tài không dùng ảnh bản đồ này làm đầu vào mà trích chuỗi theo giờ tại tọa độ năm thành phố từ Air Quality API dựa trên CAMS, ghép với thời tiết ERA5 và dự báo previous_day3 của cùng nhà cung cấp để giữ một nguồn nhất quán về tọa độ và múi giờ; tổng dữ liệu hiệu dụng là 128.180 dòng với 0% giá trị thiếu. Cách tổ chức theo ô lưới cũng giải thích giới hạn cấp thành phố của dự báo.')
heading('2. Dự báo thời tiết previous_day3',3)
para('Dự báo thời tiết tương lai lấy từ Previous Runs API với hậu tố previous_day3, nghĩa là bản dự báo phát hành 72 giờ trước giờ đích. Tại mọi gốc dự báo, toàn bộ biến fc_* của decoder 72 giờ đều đã biết trước nên không rò rỉ dữ liệu tương lai. Sau khi cắt khoảng chung mà mọi thành phố đều đủ dữ liệu, tỷ lệ thiếu của 19 trường chính và fc_* đều bằng 0%, không phải nội suy qua quãng dài.')
table('Bảng 2.1: Nhóm trường dữ liệu đầu vào',['Nhóm biến','Nội dung','Vai trò'],[
['Biến tĩnh','Thành phố, vĩ độ, kinh độ','Phân biệt đặc trưng từng đô thị'],
['Biến quá khứ','19 trường đo trong 168 giờ','Encoder học diễn biến ô nhiễm và thời tiết'],
['Biến biết trước','Lịch và 11 cột fc_* trong 72 giờ','Decoder biết thời điểm và thời tiết dự báo'],
['Biến mục tiêu','PM2.5, PM10, O3','Dự báo đồng thời ba chất theo giờ']])
heading('II. Chỉ số VN_AQI và NowCast',2)
heading('1. Cách tính NowCast',3)
para('VN_AQI được tính theo Quyết định 1459/QĐ-TCMT ngày 12/11/2019. Với PM2.5 và PM10, nồng độ giờ được tính bằng NowCast, tức trung bình có trọng số của 12 giờ gần nhất, trong đó giờ càng gần có trọng số càng lớn. Với O3, NO2, SO2 và CO, chỉ số riêng được nội suy tuyến tính từ nồng độ giờ theo các điểm gãy quy định. VN_AQI cuối cùng là giá trị lớn nhất trong các chỉ số riêng, chất đạt giá trị lớn nhất là chất gây ô nhiễm chính.')
figure('source_qd1459_vnaqi.png','Hình 2.4: Quyết định 1459/QĐ-TCMT ngày 12/11/2019 về VN_AQI',12)
para('Văn bản gốc ghi rõ số 1459/QĐ-TCMT, ban hành tại Hà Nội ngày 12 tháng 11 năm 2019 bởi Tổng cục trưởng Tổng cục Môi trường. Điều 1 ban hành kèm hướng dẫn kỹ thuật tính toán và công bố VN_AQI, Điều 2 quy định hiệu lực từ ngày ban hành và thay thế Quyết định 878/QĐ-TCMT năm 2011. Toàn bộ thang mức, điểm gãy và cách tính NowCast 12 giờ trong đề tài bám theo văn bản này.')
heading('III. Mô hình Temporal Fusion Transformer',2)
heading('1. Khái niệm, kiến trúc và cấu hình TFT',3)
para('Temporal Fusion Transformer (TFT) là kiến trúc học sâu do Lim và cộng sự đề xuất cho bài toán dự báo chuỗi thời gian đa biến ở nhiều mốc tương lai (multi-horizon forecasting). Trong bài toán tổng quát này, mỗi đối tượng có một chuỗi quan trắc theo thời gian, tại mỗi thời điểm có nhiều biến cùng được ghi nhận, và nhiệm vụ là dự báo đồng thời toàn bộ các bước tương lai trong một chân trời dự báo cho trước thay vì dự báo từng bước rồi đệ quy. Tên gọi của mô hình thể hiện hai ý chính: "Temporal" là học quan hệ phụ thuộc theo thời gian, còn "Fusion" là hợp nhất nhiều loại thông tin khác nhau vào một mạng thống nhất. TFT kết hợp mạng hồi quy LSTM để mô hình hóa diễn biến cục bộ với cơ chế tự chú ý (self-attention) của Transformer để nắm các phụ thuộc dài hạn, đồng thời được thiết kế để người dùng đọc được biến nào và thời điểm nào trong quá khứ đã ảnh hưởng tới dự báo.')
para('Điểm khác biệt cốt lõi của TFT so với các mô hình chuỗi thời gian truyền thống là đầu vào được tổ chức thành ba nhóm biến có vai trò khác nhau:')
for t in ['Biến tĩnh (static covariates): đặc trưng không đổi theo thời gian của từng chuỗi, chẳng hạn loại hình, quy mô hoặc nhóm phân loại của đối tượng được dự báo. Nhóm này giúp mô hình phân biệt các chuỗi với nhau khi học chung trên nhiều chuỗi.','Biến quá khứ đã quan sát (past observed inputs): lịch sử của biến mục tiêu cùng các biến ngoại sinh chỉ biết được trong quá khứ. Đây là phần cửa sổ quan trắc mà bộ mã hóa đọc để học xu hướng, chu kỳ và biến động gần nhất.','Biến biết trước tương lai (known future inputs): các biến mà giá trị ở những bước tương lai đã xác định ngay tại thời điểm dự báo, điển hình là thông tin lịch như giờ, thứ, tháng, ngày lễ, hoặc các kế hoạch đã được ấn định trước. Nhóm này được đưa thẳng vào bộ giải mã tại từng bước tương lai tương ứng.']:
    bullet(t)
para('Việc tách ba nhóm giúp mô hình khai thác đúng thông tin được phép dùng: biến tương lai chưa biết không bao giờ xuất hiện trong đầu vào, nên dự báo không bị rò rỉ thông tin từ đáp án. Đây là khác biệt quan trọng so với cách gộp mọi biến thành một ma trận duy nhất, vốn dễ khiến mô hình vô tình học cả những thông tin khi vận hành thực tế chưa tồn tại.')
para('Mỗi nhóm biến trước hết đi qua khối chọn biến (Variable Selection Network). Biến liên tục được chiếu tuyến tính, biến phân loại được nhúng (embedding) về cùng không gian biểu diễn, sau đó mạng tự học một bộ trọng số chọn biến tại từng thời điểm: biến hữu ích được khuếch đại, biến nhiễu hoặc không liên quan bị nén xuống gần như bằng không. Bên trong khối này, mạng phần dư có cổng (Gated Residual Network, GRN) kết hợp biến đổi phi tuyến, kết nối tắt và cổng GLU (Gated Linear Unit) để mô hình tự quyết định mức độ biến đổi cần áp dụng, kể cả bỏ qua hoàn toàn một khối khi không cần thiết. Nhờ cơ chế chọn biến, TFT làm việc tốt với dữ liệu nhiều biến mà không phải loại bỏ thủ công các biến yếu, đồng thời trọng số chọn biến chính là căn cứ để xếp hạng mức quan trọng của từng biến đầu vào.')
para('Song song với đó, khối mã hóa biến tĩnh (static covariate encoder) nén các đặc trưng tĩnh thành các véc-tơ ngữ cảnh và phát chúng đi điều tiết nhiều vị trí trong mạng: ngữ cảnh cho khối chọn biến, trạng thái khởi tạo cho LSTM và ngữ cảnh làm giàu biểu diễn trước lớp chú ý. Nhờ vậy cùng một mẫu diễn biến theo thời gian đặt trên hai chuỗi có đặc trưng tĩnh khác nhau sẽ được mô hình hiểu và dự báo khác nhau. Đây là cơ chế cho phép TFT học chung một mô hình trên nhiều chuỗi liên quan, chia sẻ quy luật chung nhưng vẫn giữ nét riêng của từng chuỗi, thay vì huấn luyện một mô hình tách biệt cho mỗi chuỗi.')
para('Phần học diễn biến theo thời gian do cặp LSTM encoder-decoder đảm nhiệm. Encoder đọc cửa sổ quá khứ, decoder sinh biểu diễn cho từng bước tương lai trong khi nhận biến biết trước của chính bước đó. LSTM giỏi nắm quan hệ cục bộ giữa các thời điểm kề nhau, chẳng hạn xu hướng tăng giảm ngắn hạn và điểm đổi chiều, nhưng khả năng nhớ các mốc ở xa bị hạn chế. Vì vậy TFT đặt thêm lớp tự chú ý theo thời gian (temporal self-attention) nhiều đầu phía trên: khi tạo dự báo cho một bước tương lai, mô hình nhìn lại toàn bộ các vị trí trong cửa sổ quá khứ và gán trọng số chú ý cho từng vị trí, qua đó bắt được các phụ thuộc dài hạn như tính chu kỳ lặp lại sau nhiều bước. Mỗi đầu chú ý có thể tập trung vào một kiểu quan hệ thời gian khác nhau, và trọng số chú ý trung bình cho biết mô hình đã dựa vào những thời điểm nào trong quá khứ.')
para('Ở đầu ra, TFT dự báo trực tiếp mọi bước trong chân trời dự báo tại nhiều phân vị (quantile) cùng lúc, phổ biến là q10, q50 và q90. Phân vị giữa q50 đóng vai trò dự báo điểm, còn khoảng giữa q10 và q90 tạo thành khoảng dự báo thể hiện mức bất định: khoảng càng rộng, tương lai càng khó đoán. Mô hình được huấn luyện bằng hàm mất mát phân vị (quantile loss, còn gọi là pinball loss), trong đó sai số bị phạt không đối xứng theo tỷ lệ của phân vị đích, nhờ đó q10 học cách nằm dưới khoảng 90% giá trị thực và q90 nằm trên khoảng 90% giá trị thực. Dự báo theo phân vị giúp người ra quyết định thấy cả kịch bản trung tâm lẫn biên dao động có thể xảy ra, thay vì chỉ một con số duy nhất.')
para('Hai cơ chế giải thích là điểm nhấn của TFT: trọng số chọn biến cho biết biến đầu vào nào quan trọng, còn trọng số chú ý cho biết thời điểm nào trong quá khứ được mô hình dựa vào nhiều nhất. Cần lưu ý đây là mức độ mô hình sử dụng thông tin, không tự nó chứng minh quan hệ nhân quả. Nhờ khả năng hợp nhất nhiều loại biến, học chung nhiều chuỗi, dự báo nhiều bước kèm khoảng bất định và giải thích được, TFT được ứng dụng rộng rãi trong các bài toán như dự báo nhu cầu bán lẻ, phụ tải điện, lưu lượng giao thông và quản lý tồn kho.')
para('Áp dụng vào đề tài, ba nhóm biến tổng quát trên tương ứng như sau: biến tĩnh là thành phố cùng vĩ độ, kinh độ, đóng vai trò đặc trưng phân biệt từng đô thị vì mức nền ô nhiễm giữa các thành phố khác nhau; biến quá khứ là 19 trường ô nhiễm và khí tượng trong 168 giờ vừa qua; biến biết trước tương lai là lịch và dự báo thời tiết fc_* của 72 giờ sắp tới, trong đó dự báo thời tiết được phát hành 72 giờ trước giờ đích nên thật sự có sẵn tại thời điểm cảnh báo, không phải quan trắc tương lai. Đầu ra là PM2.5, PM10 và O3 cho cả 72 giờ tại ba phân vị q10, q50, q90. Cách tổ chức này hợp với bài toán vì dữ liệu gồm nhiều biến thuộc nhiều loại, có biến biết trước tương lai để decoder tiếp nhận, biến tĩnh cho phép học chung năm thành phố, và yêu cầu giải thích được đáp ứng bằng mức quan trọng của biến cùng attention. Cấu hình TFT do Optuna tìm được liệt kê trong Bảng 2.2 dưới đây.')
figure('fig2_1_tft_architecture.png','Hình 2.5: Cách TFT dự báo chất lượng không khí trong đề tài',16.5)
para('Cách TFT hoạt động theo đúng dòng thời gian của bài toán. Bên trái là ba nguồn thông tin: diễn biến ô nhiễm và thời tiết trong 168 giờ vừa qua, đặc trưng của thành phố đang dự báo, cùng thời tiết và lịch của 72 giờ sắp tới đã biết trước. Ở giữa, TFT tự chọn biến quan trọng, nhớ diễn biến theo giờ bằng LSTM encoder-decoder và dùng attention để chú ý mạnh hơn vào các giờ gần nhất. Bên phải là kết quả: đường dự báo chính q50 cho PM2.5, PM10 và O3 trong 72 giờ, kèm vùng dao động q10–q90, sau đó quy đổi thành VN_AQI để cảnh báo.')
table('Bảng 2.2: Cấu hình TFT',['Thông số','Giá trị'],[
['Encoder / decoder','168 giờ / 72 giờ'],
['Hidden size','16'],['Attention heads','2'],['Hidden continuous size','32'],
['Dropout','0,264'],['Learning rate','0,00183'],['Số tham số','146.392'],
['Quantile','0,1; 0,5; 0,9'],['Early stopping','Patience 3, tối đa 15 epoch']])
heading('IV. Tối ưu siêu tham số và chống quá khớp',2)
heading('1. Tìm siêu tham số bằng Optuna và early stopping',3)
para('Optuna chạy tám trial để tìm hidden size, số attention head, hidden continuous size, dropout, learning rate, weight decay và số lớp LSTM. Mỗi trial tối đa tám epoch và dùng early stopping. Trial tốt nhất là trial 2 với validation loss 25,56.')
para('TFT final dùng cấu hình của trial tốt nhất, huấn luyện tối đa 15 epoch nhưng dừng sau bốn epoch vì epoch 0 đã tốt nhất. Việc dừng sớm ngăn mô hình tiếp tục học thuộc tập train khi validation loss đã tăng.')
heading('V. Các mô hình so sánh',2)
heading('1. Mô hình học sâu',3)
for t in ['LSTM: đọc chuỗi 168 giờ, kết hợp dự báo thời tiết của 72 giờ tương lai, huấn luyện ba seed và lấy trung bình.','iTransformer: biến thể Transformer coi mỗi biến là một token, dùng để đối chứng kiến trúc chú ý.']:
    bullet(t)
heading('2. Mô hình thống kê và mốc tham chiếu',3)
for t in ['ARIMA: mô hình thống kê đơn biến cho từng thành phố và từng chất, không dùng biến thời tiết.','Persistence: giữ nguyên giá trị hiện tại cho tương lai, là mốc tham chiếu đơn giản.','Seasonal naive: lấy giá trị cùng giờ của tuần trước, kiểm tra tính chu kỳ tuần.']:
    bullet(t)
heading('VI. Giao thức đánh giá',2)
heading('1. Chia dữ liệu theo thời gian',3)
figure('fig2_2_split.png','Hình 2.6: Chia dữ liệu theo thời gian, không xáo trộn')
para('Dữ liệu được chia theo thời gian để tránh rò rỉ tương lai vào quá khứ. Tập train kết thúc ngày 30/06/2025, validation từ 01/07/2025 đến 31/12/2025, test so sánh từ 01/01/2026 đến 09/12/2026. Các gốc dự báo cách nhau sáu giờ. Ba khoảng train, validation và test nối tiếp nhau theo đúng thứ tự thời gian, không chồng lấn, nên kết quả test phản ánh khả năng dự báo tương lai thật thay vì ghi nhớ dữ liệu đã thấy. Mô hình được chọn bằng validation của Hà Nội và TP.HCM, tập test chỉ dùng để đo kết quả cuối.')
heading('2. Chỉ số đánh giá',3)
para('Các chỉ số gồm MAE, RMSE, MAPE, sMAPE, độ đúng mức VN_AQI, precision và recall cảnh báo.')

# CHAPTER 3
heading('CHƯƠNG 3. XÂY DỰNG VÀ KIỂM THỬ',1)
figure('photo_ch3_phone_aqi.jpg','Hình 3.1: Người dùng xem chỉ số chất lượng không khí trên điện thoại',14)
para('Hình 3.1 khái quát chương xây dựng và kiểm thử: kết quả cuối cùng không chỉ là một mô hình trong notebook mà là cảnh báo người dân xem được trên điện thoại, gồm mức AQI, dự báo ba ngày và khuyến nghị hành động.')
heading('I. Pipeline hệ thống',2)
heading('1. Luồng xử lý tổng thể',3)
figure('fig3_1_pipeline.png','Hình 3.2: Pipeline từ đầu vào dữ liệu đến đầu ra cảnh báo',16)
para('Dữ liệu đi qua sáu khối theo một dòng duy nhất từ đầu vào đến đầu ra. Đầu vào là chuỗi giờ của năm thành phố từ Open-Meteo, gồm 19 trường đo và dự báo thời tiết fc_* cho tương lai. Khối tiền xử lý ghép các trường theo giờ, chuẩn hoá và cắt thành cửa sổ 168 giờ quá khứ kèm biến biết trước 72 giờ, rồi truyền cửa sổ này vào TFT. Encoder đọc 168 giờ, attention chọn các mốc quá khứ quan trọng, decoder sinh đầu ra cho 72 giờ tới gồm nồng độ PM2.5, PM10 và O3 ở ba mức q10, q50 và q90. Nồng độ dự báo được quy đổi thành VN_AQI bằng NowCast cho bụi và bảng breakpoint, lấy chỉ số lớn nhất làm chỉ số chung kèm mức và chất chính. Đầu ra cuối cùng là VN_AQI, mức ô nhiễm và khuyến nghị hiển thị trong ứng dụng kiểm tra dự báo ô nhiễm không khí. Mỗi mũi tên trong hình ghi đúng dữ liệu truyền qua giữa hai khối, nên đọc hình từ khối 1 đến khối 6 là thấy toàn bộ quá trình biến dữ liệu thô thành cảnh báo.')
heading('2. Chống rò rỉ dữ liệu',3)
para('Điểm quan trọng nhất là biến fc_* chỉ là dự báo thời tiết đã phát hành trước, không phải quan trắc tương lai thật, nên pipeline không rò rỉ đáp án.')
heading('II. Cài đặt chương trình và ứng dụng',2)
heading('1. Cấu trúc mã nguồn',3)
para('Mã nguồn được tổ chức mỗi thuật toán một file train để dễ kiểm tra và bảo vệ. File main.py là điểm vào cho tải dữ liệu, huấn luyện, báo cáo và sinh ứng dụng. File common.py chứa giao thức, VN_AQI, metrics và hàm dùng chung. Các file train_tft.py, train_lstm.py, train_arima.py, train_itransformer.py và baselines.py tách riêng từng mô hình.')
table('Bảng 3.1: Cấu trúc mã nguồn',['File','Vai trò'],[
['src/main.py','Điểm vào download, train, report, app'],
['src/common.py','Giao thức, VN_AQI, dữ liệu, metrics'],
['src/download_data.py','Tải dữ liệu năm thành phố và fc_*'],
['src/train_tft.py','Optuna và TFT final'],
['src/train_lstm.py','LSTM ba seed có nhánh fc decoder'],
['src/train_arima.py / train_itransformer.py','Mô hình so sánh'],
['src/report.py','Thống kê, VN_AQI, chỉ tiêu, quyết định app']])
heading('2. Giao diện ứng dụng',3)
figure('app_html_overview.png','Hình 3.3: Ảnh chụp trực tiếp ứng dụng kiểm tra dự báo ô nhiễm không khí, trang Hôm nay thế nào tại Hà Nội',16)
para('Ứng dụng tách rõ điều hướng tám trang chức năng ở sidebar, chọn năm thành phố ở topbar với AQI hiện tại 56 ở Hà Nội, 41 ở Hải Phòng, 26 ở Đà Nẵng, 64 ở TP.HCM và 34 ở Cần Thơ; nội dung chính gồm cảnh thành phố, đồng hồ AQI, biểu đồ 72 giờ, khung giờ sạch nhất, cảnh báo và chatbot. Cách tổ chức này giúp người dùng phổ thông xem nhanh tình hình hiện tại trước, sau đó mới đi vào dự báo chi tiết hoặc phần About chứa số liệu mô hình.')
heading('III. Quá trình huấn luyện',2)
heading('1. Thiết lập huấn luyện chính thức',3)
para('Huấn luyện chính thức dùng đủ năm thành phố, dữ liệu từ 21/01/2024 đến 24/12/2026 và 11 cột dự báo thời tiết fc_* trong decoder. Optuna chạy tám trial trên GPU T4 để chọn siêu tham số, sau đó TFT huấn luyện tối đa 15 epoch với early stopping patience 3. LSTM so sánh dùng cùng cửa sổ 168 giờ vào, 72 giờ ra, có nhánh dự báo thời tiết tương lai và lấy trung bình ba seed. Toàn bộ số liệu trong chương này thuộc lần huấn luyện chính thức đó.')
heading('2. Tìm siêu tham số bằng Optuna',3)
figure('fig3_2_optuna.png','Hình 3.4: Kết quả tìm siêu tham số bằng Optuna')
para('Trial 2 đạt validation loss thấp nhất 25,56, trong khi trial kém nhất là trial 6 ở mức 30,75 và các trial còn lại nằm trong khoảng 26,78–30,07. Kết quả này cho thấy mô hình nhỏ hơn, dropout khoảng 0,264 và learning rate khoảng 0,00183 phù hợp hơn với lượng dữ liệu hiện có. Optuna vì vậy không chỉ là bước phụ mà trực tiếp giúp chọn cấu hình giảm quá khớp.')
heading('3. Loss và early stopping',3)
figure('fig3_3_val_loss.png','Hình 3.5: Loss huấn luyện và kiểm định của TFT')
para('Validation loss tốt nhất ngay tại epoch 0 với giá trị 27,40, sau đó tăng và dao động ở các epoch tiếp theo. Train loss giảm từ 24,76 ở epoch 0 xuống 19,36 ở epoch 2 trong khi validation loss tăng lên 31,58 ở epoch 1 và 30,91 ở epoch 3; khoảng cách hai đường là dấu hiệu quá khớp chưa hết hẳn. Early stopping dừng huấn luyện sau bốn epoch và giữ checkpoint epoch 0, ngăn mô hình tiếp tục ghi nhớ tập train.')
heading('4. Attention',3)
figure('fig3_4_attention.png','Hình 3.6: Mười vị trí quá khứ được TFT chú ý nhất')
para('Attention tập trung mạnh vào giờ gần nhất 167 với trọng số trung bình khoảng 0,0180, tiếp theo là 166 ở mức 0,0166 và 165 ở mức 0,0150; một cụm quanh vị trí 143–146 đạt khoảng 0,0123–0,0131, tương ứng khoảng một ngày trước gốc dự báo. Điều này hợp lý vì nồng độ chất ô nhiễm có tính liên tục ngắn hạn và chu kỳ ngày. Mô hình không chú ý đều cả tuần mà ưu tiên trạng thái gần hiện tại và cùng khung giờ của ngày trước.')
heading('5. Mức quan trọng của biến',3)
figure('fig3_5_importance.png','Hình 3.7: Mức quan trọng của biến đầu vào trong TFT',16)
para('Ở encoder, thứ trong tuần chiếm 14,99%, PM2.5 chiếm 14,21%, O3 chiếm 10,81%, gió giật 7,16% và PM10 4,17%. Ở decoder, thành phần cos của hướng gió dự báo chiếm 11,10%, hai thành phần sin/cos của giờ trong ngày chiếm 10,22% và 9,59%, tốc độ gió dự báo 6,91%, thành phần sin của hướng gió 6,88%, mây 5,70% và độ ẩm 5,64%. Kết quả này chứng minh biến thời tiết tương lai thực sự được mô hình sử dụng, đặc biệt là gió, yếu tố quyết định khuếch tán bụi. Tuy nhiên, variable importance chỉ cho biết mức mô hình dùng biến, không tự chứng minh quan hệ nhân quả.')
heading('IV. Kết quả kiểm thử và so sánh mô hình',2)
heading('1. MAE validation và test',3)
table('Bảng 3.2: Kết quả MAE validation và test Hà Nội + TP.HCM',['Mô hình','Validation MAE','Test MAE'],[
['LSTM','15,61','15,69'],['TFT','15,78','14,28'],['iTransformer','18,50','18,62'],['Persistence','19,52','17,92'],['Seasonal naive','21,63','21,86'],['ARIMA','26,37','24,51']])
figure('fig3_6_model_mae.png','Hình 3.8: So sánh MAE Hà Nội + TP.HCM giữa các mô hình',16)
para('LSTM và TFT đứng đầu trên validation với MAE lần lượt 15,61 và 15,78, thấp hơn iTransformer 18,50, persistence 19,52, seasonal naive 21,63 và ARIMA 26,37. Trên test, TFT đạt MAE thấp nhất 14,28, tiếp theo là LSTM 15,69; khoảng cách tới ARIMA lên tới 10,23. Các con số này cho thấy mô hình học sâu nhiều biến, đặc biệt TFT với biến thời tiết biết trước trong decoder, khai thác được quan hệ phi tuyến tốt hơn hẳn mô hình thống kê đơn biến và các mốc tham chiếu đơn giản.')
heading('2. PM2.5 tại mốc 24 giờ',3)
table('Bảng 3.3: Kết quả PM2.5 mốc 24 giờ trên tập test',['Mô hình','Hà Nội MAE','Hà Nội MAPE','TP.HCM MAE','TP.HCM MAPE'],[
['TFT','15,29','40,66%','8,52','31,68%'],
['LSTM','14,79','36,59%','7,78','28,28%'],
['iTransformer','18,29','44,26%','7,89','27,59%'],
['ARIMA','22,88','41,01%','10,51','32,14%']])
figure('fig3_7_pm25_models.png','Hình 3.9: MAE và MAPE PM2.5 mốc 24 giờ theo mô hình',16)
para('Chỉ tiêu MAE 15 µg/m³ đạt ở TP.HCM với mọi mô hình được so sánh, từ 7,78 của LSTM tới 10,51 của ARIMA, và đạt ở Hà Nội với LSTM ở mức 14,79; TFT tại Hà Nội đạt 15,29 nên chỉ vượt ngưỡng 0,29. Ngược lại, MAPE thấp nhất vẫn là 27,59% của iTransformer tại TP.HCM và 36,59% của LSTM tại Hà Nội, đều cao hơn nhiều so với đường chỉ tiêu 12%. Nguyên nhân là PM2.5 theo giờ biến động mạnh và có nhiều giờ nồng độ thấp, khiến sai số tương đối bị phóng đại. Vì vậy, kết luận trung thực là đề tài đạt tốt chỉ tiêu sai số tuyệt đối nhưng chưa đạt chỉ tiêu MAPE.')
heading('3. Sai số theo mốc dự báo',3)
figure('fig3_8_horizon.png','Hình 3.10: Sai số PM2.5 theo mốc dự báo 24, 48 và 72 giờ')
para('MAE tăng dần khi mốc dự báo xa hơn ở cả hai thành phố, đúng với bản chất dự báo đa bước. Tại Hà Nội, TFT tăng từ 15,29 ở 24 giờ lên 15,46 ở 48 giờ và 15,61 ở 72 giờ, trong khi LSTM tăng nhanh hơn từ 14,79 lên 15,59 rồi 16,17, nên LSTM tốt hơn ở 24 giờ nhưng TFT tốt hơn ở hai mốc xa. Tại TP.HCM, TFT tăng từ 8,52 lên 8,73, còn LSTM tăng từ 7,78 lên 8,47 và giữ lợi thế ở cả ba mốc. Sơ đồ cho thấy TFT phát huy tốt hơn ở dự báo dài hạn tại thành phố có biến động lớn, còn LSTM ổn định hơn ở thành phố có nồng độ thấp và đều hơn.')
heading('V. Kiểm thử cảnh báo VN_AQI và ứng dụng',2)
heading('1. Cảnh báo VN_AQI',3)
table('Bảng 3.4: Kết quả cảnh báo VN_AQI trên tập test Hà Nội + TP.HCM',['Mô hình','Đúng mức','Recall ≥101','Recall ≥151'],[
['TFT','59,34%','52,51%','22,64%'],['LSTM','61,25%','39,27%','4,95%']])
figure('fig3_9_vnaqi.png','Hình 3.11: Chất lượng cảnh báo VN_AQI của TFT và LSTM')
para('LSTM đúng mức VN_AQI 61,25%, cao hơn TFT 59,34% khoảng 1,91 điểm phần trăm, nhưng TFT phát hiện cảnh báo tốt hơn rõ rệt: recall tại mốc 101 là 52,51% so với 39,27%, còn tại mốc Xấu từ 151 trở lên là 22,64% so với 4,95%. Đây là lý do ứng dụng dùng forecast TFT, bên cạnh vai trò thuật toán chính và kết quả test MAE tốt nhất, dù validation MAE của LSTM thấp hơn một chút. Tuy vậy, recall vẫn chưa đủ cao để coi là hệ thống cảnh báo vận hành tin cậy, ứng dụng phải ghi rõ giới hạn này.')
heading('2. Forecast 72 giờ',3)
figure('fig3_10_forecast.png','Hình 3.12: Dự báo VN_AQI 72 giờ của TFT',15)
para('VN_AQI dự báo của Hà Nội dao động trong khoảng 52–164 và đạt đỉnh 164 ở cuối cửa sổ 72 giờ, tức vượt mốc Xấu 151; TP.HCM dao động 31–78, nằm trong vùng Tốt đến Trung bình và không chạm mốc Kém 101. Biểu đồ nền màu giúp người dùng nhận ra ngay khoảng thời gian cần chú ý mà không cần đọc bảng số. Đây là đầu ra trực tiếp phục vụ chức năng cảnh báo, chọn giờ ra ngoài và khuyến nghị trong ứng dụng.')
heading('3. Kiểm thử ứng dụng',3)
para('Kiểm thử ứng dụng cho thấy đủ năm thành phố, mỗi thành phố có 72 giờ forecast, chuyển thành phố và chuyển trang giữ đúng trạng thái, chatbot trả lời từ dữ liệu dự báo, từ chối khẳng định theo quận huyện và từ chối chẩn đoán hoặc kê thuốc. Ứng dụng là một file HTML độc lập, không cần thư viện ngoài khi mở.')
heading('VI. Phân tích hạn chế',2)
heading('1. Hạn chế dữ liệu và chỉ tiêu',3)
for t in ['Dữ liệu lưới mô hình đại diện cấp thành phố, không thay thế trạm quan trắc và không dự báo theo quận, huyện.','MAPE mốc 24 giờ chưa đạt 12% ở mọi mô hình, được chấp nhận là thiếu sót của bài toán.','TFT vẫn quá khớp từ epoch đầu, dù early stopping và Optuna đã giảm hậu quả.']:
    bullet(t)
heading('2. Hạn chế vận hành và so sánh',3)
for t in ['Recall cảnh báo mức Xấu còn thấp, chưa đủ tin cậy cho vận hành thực tế.','Forecast ứng dụng tính từ mốc cuối dữ liệu lịch sử, chưa phải dữ liệu thời gian thực.','ARIMA dùng gốc dự báo thưa hơn và iTransformer không có nhánh biến biết trước như TFT/LSTM nên so sánh là đối chiếu xu hướng, không hoàn toàn cùng điều kiện đầu vào.']:
    bullet(t)

# CHAPTER 4
heading('CHƯƠNG 4. KẾT LUẬN',1)
figure('photo_ch4_running.jpg','Hình 4.1: Chạy bộ buổi sáng trong công viên xanh',15)
para('Hình 4.1 khái quát chương kết luận: giá trị cuối cùng của hệ thống là giúp người dân chọn đúng thời điểm vận động ngoài trời khi không khí sạch, đồng thời tránh những khung giờ ô nhiễm cao.')
heading('I. Kết quả đạt được',2)
heading('1. Kết quả mô hình',3)
para('Đề tài đã xây dựng được hệ thống dự báo chất lượng không khí đa bước cho năm thành phố lớn bằng Temporal Fusion Transformer, sử dụng dữ liệu Open-Meteo nhất quán theo giờ, biến dự báo thời tiết tương lai trong decoder và công thức VN_AQI theo quy định Việt Nam. TFT đạt validation MAE 15,78 và test MAE 14,28 tại Hà Nội và TP.HCM, là kết quả test tốt nhất trong các mô hình so sánh.')
heading('2. Kết quả ứng dụng',3)
para('Chỉ tiêu MAE PM2.5 mốc 24 giờ đạt tại TP.HCM và đạt tại Hà Nội với LSTM; TFT tại Hà Nội đạt 15,29 µg/m³, gần ngưỡng 15. Ứng dụng kiểm tra dự báo ô nhiễm không khí đã hoàn thiện với sáu chức năng chính, chatbot phụ, minh họa riêng cho từng thành phố, sidebar chức năng, chọn thành phố ở topbar và trang About chứa sơ đồ huấn luyện, biểu đồ so sánh mô hình.')
heading('II. Hạn chế',2)
heading('1. Chỉ tiêu MAPE',3)
para('Hạn chế lớn nhất là MAPE mốc 24 giờ chưa đạt 12% ở bất kỳ mô hình nào. Phân tích cho thấy ngay cả khi biết trước thời tiết và chất ô nhiễm tương lai trong thử nghiệm oracle, MAPE tại Hà Nội vẫn khoảng 17,80%, vì vậy chỉ tiêu này rất khó đạt với dự báo từng giờ tại mốc 24 giờ. Đề tài ghi nhận đây là thiếu sót của bài toán và tập trung giảm sai số tuyệt đối xuống mức thấp nhất có thể.')
heading('2. Dữ liệu và vận hành',3)
para('Ngoài ra, dữ liệu là lưới mô hình chứ không phải trạm đo, forecast chưa cập nhật thời gian thực, TFT còn quá khớp sớm và recall cảnh báo mức Xấu còn thấp. Các giới hạn này cần được trình bày thẳng thắn khi bảo vệ và khi đưa ứng dụng vào sử dụng thử nghiệm.')
heading('III. Hướng phát triển',2)
heading('1. Dữ liệu và cập nhật thời gian thực',3)
for t in ['Kết nối dữ liệu trạm quan trắc mặt đất để hiệu chỉnh sai lệch của dữ liệu lưới mô hình.','Cập nhật dữ liệu và forecast theo giờ, huấn luyện lại định kỳ và theo dõi trôi dữ liệu.','Dùng bản dự báo thời tiết mới nhất cho từng mốc thay vì chỉ previous_day3 khi vận hành thật.']:
    bullet(t)
heading('2. Mô hình và cảnh báo',3)
for t in ['Thử ensemble TFT và LSTM với căn chỉnh gốc dự báo đúng theo thời gian đích.','Bổ sung dữ liệu giao thông, phát thải và cảm biến mật độ cao để tiến tới dự báo theo khu vực.','Tối ưu ngưỡng cảnh báo theo chi phí bỏ sót và báo động giả cho từng nhóm người dùng.']:
    bullet(t)
heading('3. Tổng kết',3)
para('Nhìn chung, đề tài đáp ứng mục tiêu xây dựng mô hình TFT dự báo đa bước, so sánh với các mô hình khác, giải thích được kết quả và đưa vào ứng dụng kiểm tra dự báo ô nhiễm không khí trực quan. Giá trị chính của đề tài nằm ở pipeline hoàn chỉnh, đánh giá trung thực và khả năng mở rộng thành hệ thống cảnh báo sớm khi có dữ liệu quan trắc thời gian thực.')
heading('TÀI LIỆU THAM KHẢO',1)
refs=[
'[1] Lim, B., Arık, S. Ö., Loeff, N., & Pfister, T. (2021). Temporal Fusion Transformers for interpretable multi-horizon time series forecasting. International Journal of Forecasting, 37(4), 1748–1764.',
'[2] Hochreiter, S., & Schmidhuber, J. (1997). Long Short-Term Memory. Neural Computation, 9(8), 1735–1780.',
'[3] Liu, Y., Hu, T., Zhang, H., Wu, H., Wang, S., Ma, L., & Long, M. (2024). iTransformer: Inverted Transformers Are Effective for Time Series Forecasting. ICLR 2024.',
'[4] Akiba, T., Sano, S., Yanase, T., Ohta, T., & Koyama, M. (2019). Optuna: A Next-generation Hyperparameter Optimization Framework. KDD 2019.',
'[5] Tổng cục Môi trường. (2019). Quyết định 1459/QĐ-TCMT về việc ban hành hướng dẫn kỹ thuật tính toán và công bố chỉ số chất lượng không khí Việt Nam.',
'[6] Open-Meteo. Air Quality API, Historical Weather API và Previous Runs API. https://open-meteo.com/',
'[7] European Centre for Medium-Range Weather Forecasts. Copernicus Atmosphere Monitoring Service và ERA5 reanalysis.',
'[8] PyTorch Forecasting. TemporalFusionTransformer documentation. https://pytorch-forecasting.readthedocs.io/']
for r in refs: para(r)
for r in ['[9] Nguồn Hình 1.1: https://air-purifier-vietnam.com/hanoi-struggles-persistent-fine-dust-pollution','[10] Nguồn Hình 2.1: https://upload.wikimedia.org/wikipedia/commons/2/25/NSW_EPA_air_quality_monitoring_station.jpg','[11] Nguồn Hình 2.3: Open-Meteo Maps. https://maps.open-meteo.com/','[12] Nguồn Hình 2.4: Tổng cục Môi trường. Quyết định 1459/QĐ-TCMT ngày 12/11/2019. https://vea.mae.gov.vn/Data/files/QD%201459%20TCMT%20ngay%2012_11_2019%20AQI(1).pdf','[13] Nguồn Hình 3.1: https://www.impiantinews.it/rivista/rci/page/100/','[14] Nguồn Hình 4.1: https://nievremedical.fr/']: para(r)

# No header text in any section; PAGE footer only in body section.
# Restart Arabic numbering at 1. Front sections have no footer text.
body_sectPr=doc.sections[-1]._sectPr
for tag in ('w:type','w:pgNumType','w:titlePg','w:pgBorders'):
    for el in body_sectPr.findall(qn(tag)): body_sectPr.remove(el)
_typ=OxmlElement('w:type'); _typ.set(qn('w:val'),'nextPage'); body_sectPr.insert(0,_typ)
_pg=OxmlElement('w:pgNumType'); _pg.set(qn('w:fmt'),'decimal'); _pg.set(qn('w:start'),'1')
_at=len(body_sectPr)
for _i,_ch in enumerate(body_sectPr):
    if _ch.tag in (qn('w:cols'),qn('w:docGrid')): _at=_i; break
body_sectPr.insert(_at,_pg)
for sec in doc.sections:
    sec.different_first_page_header_footer=False
    for _header in (sec.header, sec.first_page_header, sec.even_page_header):
        if _header.is_linked_to_previous:
            continue
        for _hp in _header.paragraphs:
            _hp.clear()
        for _table in _header.tables:
            for _row in _table.rows:
                for _cell in _row.cells:
                    for _hp in _cell.paragraphs:
                        _hp.clear()
for sec in doc.sections[-1:]:
    fp=sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
    fp.clear()
    fp.alignment=WD_ALIGN_PARAGRAPH.CENTER; fmt(fp,first=0,align=WD_ALIGN_PARAGRAPH.CENTER,before=0)
    fp._p.append(_fld_char('begin')); fp._p.append(_instr(' PAGE '))
    fp._p.append(_fld_char('separate'))
    r=fp.add_run('1'); r.font.name='Times New Roman'; r.font.size=Pt(13)
    fp._p.append(_fld_char('end'))
# Margins 3-2-2-2 cm on every section (front matter and body).
for _sec in doc.sections:
    _sec.left_margin=Cm(3); _sec.right_margin=Cm(2); _sec.top_margin=Cm(2); _sec.bottom_margin=Cm(2)
doc.core_properties.title=TITLE; doc.core_properties.author='Vũ Việt Bách'
doc.save(str(OUT)); print(OUT)
