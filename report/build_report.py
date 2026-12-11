# -*- coding: utf-8 -*-
"""Build the Chinese project report (DOCX).

Run from the repository root:

    python report/build_report.py

If ``report/toc.json`` exists it supplies the printed page numbers used in the
table of contents (written by ``report/make_toc.py``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
FIGS = ROOT / "results" / "figures"
OUT = HERE / "信息论课程项目报告_短包通信.docx"
TOC_JSON = HERE / "toc.json"

BODY_FONT = "宋体"
LATIN = "Times New Roman"
HEAD_FONT = "黑体"
BODY_SIZE = 10.5
LINE = 1.4
TEXT_WIDTH = 14.66  # cm, A4 minus 3.17 cm margins on both sides

PAGES = json.loads(TOC_JSON.read_text(encoding="utf-8")) if TOC_JSON.exists() else {}

# headings, in document order, with the level used in the contents list
TOC_ENTRIES = [
    ("1　引言", 1),
    ("2　理论基础", 1),
    ("2.1　二进制对称信道与容量", 2),
    ("2.2　三种方案的帧错误率", 2),
    ("2.3　有限块长", 2),
    ("2.4　双状态突发信道", 2),
    ("3　实验方法", 1),
    ("3.1　仿真系统", 2),
    ("3.2　实验配置", 2),
    ("3.3　统计口径", 2),
    ("3.4　突发实验的公平对照", 2),
    ("4　基准结果", 1),
    ("4.1　帧错误率随信道质量的变化", 2),
    ("4.2　与解析式的对照", 2),
    ("4.3　码率与可靠性的权衡", 2),
    ("4.4　与容量的比较", 2),
    ("5　扩展：突发错误与交织", 1),
    ("6　讨论与局限", 1),
    ("7　结论", 1),
    ("参考文献", 1),
    ("附录 A　完整基准结果", 1),
]


# ============================================================================
# low-level helpers
# ============================================================================
def set_font(run, size=BODY_SIZE, east=BODY_FONT, latin=LATIN, bold=False, italic=False):
    run.font.name = latin
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:eastAsia"), east)


_TOKEN = re.compile(r"(_)\{([^}]*)\}|(\^)\{([^}]*)\}")


def add_rich(paragraph, text, **font_kwargs):
    """Add text, interpreting ``_{x}`` as subscript and ``^{x}`` as superscript."""
    pos = 0
    for match in _TOKEN.finditer(text):
        if match.start() > pos:
            set_font(paragraph.add_run(text[pos:match.start()]), **font_kwargs)
        if match.group(2) is not None:
            run = paragraph.add_run(match.group(2))
            set_font(run, **font_kwargs)
            run.font.subscript = True
        else:
            run = paragraph.add_run(match.group(4))
            set_font(run, **font_kwargs)
            run.font.superscript = True
        pos = match.end()
    if pos < len(text):
        set_font(paragraph.add_run(text[pos:]), **font_kwargs)


def body(text, indent=True, size=BODY_SIZE, space_before=0, space_after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(size * 2) if indent else Pt(0)
    pf.line_spacing = LINE
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_rich(p, text, size=size)
    return p


def h1(text):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.first_line_indent = Pt(0)
    set_font(p.add_run(text), size=15, east=HEAD_FONT, bold=True)
    return p


def h2(text):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.first_line_indent = Pt(0)
    set_font(p.add_run(text), size=12.5, east=HEAD_FONT, bold=True)
    return p


def plain_heading(text, size=15):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(10)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(text), size=size, east=HEAD_FONT, bold=True)
    return p


def caption(text, before=3, after=8, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_rich(p, text, size=9)
    return p


def equation(parts, number):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(5)
    pf.space_after = Pt(5)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH / 2), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)

    set_font(p.add_run("\t"), size=11)
    for text, kind in parts:
        r = p.add_run(text)
        set_font(r, size=11, italic=True)
        if kind == "sup":
            r.font.superscript = True
        elif kind == "sub":
            r.font.subscript = True
    set_font(p.add_run(f"\t（{number}）"), size=11)
    return p


def figure(filename, width_cm, cap):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.0  # a multiple here would inflate the image line box
    pf.space_before = Pt(4)
    pf.space_after = Pt(0)
    pf.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIGS / filename), width=Cm(width_cm))
    caption(cap, before=2, after=6)


def _cell_border(cell, edge, size):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    element = OxmlElement(f"w:{edge}")
    element.set(qn("w:val"), "single")
    element.set(qn("w:sz"), str(size))
    element.set(qn("w:space"), "0")
    element.set(qn("w:color"), "000000")
    borders.append(element)


def table(header, rows, cap, widths, aligns=None):
    """Three-line table that is kept on a single page."""
    caption(cap, before=7, after=2, keep=True)

    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.autofit = False
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(layout)

    aligns = aligns or ["center"] * len(header)
    for row_idx, values in enumerate([header] + rows):
        row = t.rows[row_idx]
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for col_idx, value in enumerate(values):
            cell = row.cells[col_idx]
            cell.width = Cm(widths[col_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            pf = p.paragraph_format
            pf.first_line_indent = Pt(0)
            pf.line_spacing = 1.0
            pf.space_before = Pt(2)
            pf.space_after = Pt(2)
            # keep the whole table on one page
            pf.keep_with_next = row_idx < len(rows)
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if row_idx == 0 or aligns[col_idx] == "center"
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            add_rich(p, str(value), size=9, bold=(row_idx == 0))

            if row_idx == 0:
                _cell_border(cell, "top", 12)
                _cell_border(cell, "bottom", 6)
            if row_idx == len(rows):
                _cell_border(cell, "bottom", 12)
    return t


def add_page_number(section, fmt="decimal", start=1):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)

    for kind in ("begin", "instr", "separate", "text", "end"):
        run = p.add_run()
        if kind == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = " PAGE "
        elif kind == "text":
            el = OxmlElement("w:t")
            el.text = "1"
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        run._r.append(el)
        set_font(run, size=9)

    sectPr = section._sectPr
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pg)
    else:
        sectPr.append(pg)


# ============================================================================
# document
# ============================================================================
doc = Document()

normal = doc.styles["Normal"]
normal.font.name = LATIN
normal.font.size = Pt(BODY_SIZE)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
normal.paragraph_format.line_spacing = LINE

for name, size, before, after in (("Heading 1", 15, 10, 4), ("Heading 2", 12.5, 7, 2)):
    style = doc.styles[name]
    style.font.name = HEAD_FONT
    style.font.size = Pt(size)
    style.font.bold = True
    style.font.color.rgb = RGBColor(0, 0, 0)
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), HEAD_FONT)
    style.paragraph_format.space_before = Pt(before)
    style.paragraph_format.space_after = Pt(after)
    style.paragraph_format.keep_with_next = True
    style.paragraph_format.line_spacing = 1.2

for section in doc.sections:
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.17)
    section.right_margin = Cm(3.17)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)

# ============================================================================
# cover
# ============================================================================
for _ in range(3):
    body("", indent=False)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.first_line_indent = Pt(0)
set_font(p.add_run("《信息论》课程项目报告"), size=16, east=HEAD_FONT, bold=True)

for _ in range(2):
    body("", indent=False)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.first_line_indent = Pt(0)
p.paragraph_format.space_after = Pt(6)
set_font(p.add_run("短包通信的可靠性与码率权衡"), size=24, east=HEAD_FONT, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.first_line_indent = Pt(0)
set_font(p.add_run("——基于二进制对称信道的仿真研究"), size=15, east=HEAD_FONT)

for _ in range(6):
    body("", indent=False)

for label in ("系　　别", "专　　业", "姓　　名", "学　　号"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_after = Pt(8)
    set_font(p.add_run(f"{label}：________________"), size=14)

for _ in range(4):
    body("", indent=False)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.first_line_indent = Pt(0)
set_font(p.add_run("2026 年 12 月"), size=12)

# ============================================================================
# front matter
# ============================================================================
front = doc.add_section(WD_SECTION.NEW_PAGE)
add_page_number(front, fmt="lowerRoman", start=1)

plain_heading("摘　要")
body(
    "为研究短包通信中冗余与效率的权衡，在二进制对称信道上建立三种传输方案的仿真系统："
    "不编码、汉明（7,4）码与三重重复码，同一四比特信息帧的码率分别为 1、4/7 与 1/3。"
    "系统以帧矩阵向量化实现编码、加噪与译码，并由 43 项自动测试验证，其中 128 例穷举"
    "单比特翻转、336 例穷举双比特翻转。在 7 个信道翻转概率与 3 个随机种子上共仿真 1 620 "
    "万帧，实测帧错误率与解析式在 95% 置信区间内一致，最大绝对偏差为 0.00073，相当于 "
    "1.6 个标准误。p = 0.10 时三种方案的帧错误率分别为 0.344、0.150 与 0.108；重复码的"
    "帧错误率最低，但每个信息比特占用 3 次信道使用，为汉明码的 1.71 倍。以容量为基准，"
    "汉明码的码率在 p 超过约 0.088 后进入容量之外，其 0.150 的帧错误率由信息论下界决定"
    "而非实现缺陷。扩展实验在相同平均翻转率下用吉尔伯特–埃利奥特双状态信道产生突发错误："
    "汉明码的帧错误率由 0.0102 升至 0.0379，深度为 16 帧的块交织使其回到 0.0106；未编码"
    "方案反而由 0.0912 降至 0.0712，说明平均错误率不足以刻画信道对短码的影响。"
)
body("")
p = doc.add_paragraph()
p.paragraph_format.first_line_indent = Pt(0)
set_font(p.add_run("关键词："), size=BODY_SIZE, bold=True)
set_font(p.add_run("短包通信；汉明码；帧错误率；信道容量；突发信道；交织"), size=BODY_SIZE)

# --- contents (static, so it prints correctly without a field update) ---
doc.add_page_break()
plain_heading("目　录")

for title, level in TOC_ENTRIES:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(0 if level == 1 else 21)
    pf.line_spacing = 1.3
    pf.space_before = Pt(4 if level == 1 else 0)
    pf.space_after = Pt(0)
    pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    set_font(p.add_run(title), size=10.5, bold=(level == 1))
    set_font(p.add_run("\t"), size=10.5)
    set_font(p.add_run(str(PAGES.get(title, ""))), size=10.5)

# ============================================================================
# body
# ============================================================================
main = doc.add_section(WD_SECTION.NEW_PAGE)
add_page_number(main, fmt="decimal", start=1)

# ---------------------------------------------------------------- 1
h1("1　引言")
body(
    "短包通信是物联网、工业控制与告警系统的常见形态。传感器每帧只发送数十比特，控制指令"
    "更短，而时延约束不允许使用长码。Shannon 的信道编码定理指出，只要码率低于容量，就存在"
    "使错误概率任意小的码，但该结论以码长趋于无穷为前提[1]。在四比特信息帧这样的有限块长"
    "下，冗余带来的可靠性收益与信道使用开销如何权衡，是本文要回答的问题。"
)
body(
    "本文以二进制对称信道（BSC）为模型，比较三种传输同一四比特帧的方案：不编码，四比特"
    "信息占用四次信道使用；汉明（7,4）码，占用七次；三重重复码，占用十二次。围绕三个问题"
    "展开：三种方案的帧错误率随信道质量如何变化，能否由解析式准确预测；码率与可靠性之间"
    "存在怎样的取舍；当错误成串出现时，上述结论是否仍然成立。第 2 节给出信息论工具，"
    "第 3 节说明实验协议，第 4 与第 5 节报告结果。"
)

# ---------------------------------------------------------------- 2
h1("2　理论基础")

h2("2.1　二进制对称信道与容量")
body("BSC 以翻转概率 p 独立地翻转每一个传输比特，接收端无法得知哪一位被翻转。其容量为")
equation(
    [
        ("C(p) = 1 − h", None), ("2", "sub"), ("(p)", None),
    ],
    1,
)
body(
    "其中 h_{2}(p) = −p log_{2} p − (1 − p) log_{2}(1 − p) 为二元熵函数。容量是每信道使用"
    "可可靠传输的比特数上界，且是码长趋于无穷时的渐近上界。"
)

h2("2.2　三种方案的帧错误率")
body("帧错误率（FER）定义为译码后至少一个信息位出错的帧所占比例。不编码时，四比特中至少一位翻转：")
equation(
    [("FER", None), ("unc", "sub"), (" = 1 − (1 − p)", None), ("4", "sup")],
    2,
)
body(
    "汉明（7,4）码取系统形式 G = [I_{4} | P]、H = [P^{T} | I_{3}]。H 的七列恰好是七个非零"
    "三位向量，因而每个单比特错误对应一个不同的伴随式，译码器可以定位错误位而不只是检出错误。"
)
body(
    "设错误图样为 e。若 e 的重量为 0 或 1，译码正确。若重量不小于 2，伴随式非零并指向某一列 "
    "h_{k}；译码器翻转第 k 位后，残余 r = e ⊕ e_{k} 的伴随式为零，即 r 是一个非零码字。本码"
    "的非零码字不可能只落在校验位上（三个校验列线性无关），故 r 至少改变一个信息位。因此"
    "译码正确的充要条件是错误重量为 0 或 1，从而"
)
equation(
    [
        ("FER", None), ("H", "sub"), (" = 1 − [(1 − p)", None), ("7", "sup"), (" + 7p(1 − p)", None),
        ("6", "sup"), ("]", None),
    ],
    3,
)
body("对本文使用的伴随式译码器是精确等式，而不是近似。")
body("重复码把每个信息位重复三次，接收端按多数表决恢复。单个比特经表决后仍错的概率为")
equation(
    [
        ("b(p) = 3p", None), ("2", "sup"), (" − 2p", None), ("3", "sup"), ("，　　FER", None),
        ("rep", "sub"), (" = 1 − [1 − b(p)]", None), ("4", "sup"),
    ],
    4,
)

h2("2.3　有限块长")
body("Polyanskiy 等给出最大可达码率在有限块长下的正态近似[4]：")
equation(
    [
        ("R ≈ C − ", None), ("√", None), ("(V/n)", None), ("　Q", None), ("−1", "sup"), ("(ε)", None),
    ],
    5,
)
body(
    "其中 V 为信道散度，Q^{−1} 为标准正态尾函数的反函数，n 为块长，ε 为允许的错误概率。"
    "该式说明容量与短码之间存在随 1/√n 收缩的间隙。对 n = 7 的情形，本文只用它作定性说明，"
    "不用于定量预测。"
)

h2("2.4　双状态突发信道")
body(
    "Gilbert–Elliott 模型用“好”“坏”两个状态描述成串错误[5]：好状态以 p_{G} 翻转，坏状态以 "
    "p_{B} 翻转，状态按 p_{GB} 与 p_{BG} 逐比特转移。稳态下坏状态的概率与平均翻转率为"
)
equation(
    [
        ("π", None), ("B", "sub"), (" = p", None), ("GB", "sub"), (" / (p", None), ("GB", "sub"),
        (" + p", None), ("BG", "sub"), ("),　　", None), ("p̄", None), (" = (1 − π", None),
        ("B", "sub"), (")p", None), ("G", "sub"), (" + π", None), ("B", "sub"), ("p", None), ("B", "sub"),
    ],
    6,
)

# ---------------------------------------------------------------- 3
h1("3　实验方法")

h2("3.1　仿真系统")
body(
    "仿真以“帧数 × 比特数”的整数矩阵表示一批帧，编码、加噪与译码都是矩阵运算，单次实验无需"
    "逐帧循环。汉明译码按伴随式规则预生成 8 项查表，运行时只做索引。三种方案共用同一批信息"
    "比特（共同随机数），噪声实现相互独立，以减少方案之间比较的方差。"
)
body(
    "正确性由 43 项自动测试保证。16 种消息各取 8 种情形（无误传输与 7 个单比特翻转位置），"
    "共 128 例全部纠正；21 种双比特错误位置与 16 种消息组合的 336 例全部译错，与 2.2 节的"
    "论证一致；生成矩阵与校验矩阵满足 GH^{T} = 0，码的最小距离为 3。"
)

h2("3.2　实验配置")
body(
    "表 1 汇总基准实验的配置。每个（p，方案，种子）单元仿真 20 万帧，p ≤ 0.02 时增至 40 万帧，"
    "以补偿极低的错误率。7 个概率档、3 个种子、3 种方案合计 1 620 万帧，完整运行约 6 s。"
)
table(
    ["项目", "配置", "用途"],
    [
        ["信息帧", "k = 4 bit", "三种方案传输同一消息"],
        ["信道编码", "无编码 4；汉明 7；重复 12", "码率分别为 1、0.571、0.333"],
        ["翻转概率 p", "0.01 至 0.20，共 7 档", "覆盖低噪声到中等噪声"],
        ["每格帧数", "20 万帧（p ≤ 0.02 时 40 万帧）", "控制蒙特卡洛误差"],
        ["随机种子", "0、1、2", "估计种子间波动"],
        ["总帧数", "1 620 万帧", "单次完整运行约 6 s"],
    ],
    "表 1　基准实验配置",
    [3.0, 7.2, 4.4],
    ["center", "left", "left"],
)

h2("3.3　统计口径")
body(
    "所有结果按帧统计，不以比特计。每个单元的置信区间用 95% 的 Wilson 得分区间计算，"
    "而不采用正态近似：p = 0.01 时重复码的帧错误率约为 0.0012，正态区间会给出负的下界。"
    "三个种子合并后报告点估计与区间；原始结果表同时保存帧数与错误帧数，便于复算。"
)

h2("3.4　突发实验的公平对照")
body(
    "突发实验比较三种条件：与突发序列实际翻转率相同的 BSC、不加交织的突发信道、加交织的突发"
    "信道。三种条件使用同一条错误序列，交织只改变比特的发送顺序；BSC 参照的 p 取该序列的"
    "实际翻转率，使三种条件的边缘翻转率完全一致。交织器为深度 16 帧的块交织，发送端按行写入、"
    "按列读出，接收端反向恢复，代价是约 16 × 7 = 112 次信道使用的缓冲时延。表 2 给出信道参数。"
)
table(
    ["参数", "取值", "含义"],
    [
        ["p_{G}", "0.001", "好状态的翻转概率"],
        ["p_{B}", "0.30", "坏状态的翻转概率"],
        ["p_{GB}", "0.02", "好状态每比特离开的概率"],
        ["p_{BG}", "0.25", "坏状态每比特离开的概率"],
        ["稳态坏状态比例", "0.074", "p_{GB} / (p_{GB} + p_{BG})"],
        ["平均游程", "好 50 bit，坏 4 bit", "1/p_{GB} 与 1/p_{BG}"],
        ["平均翻转率", "0.0231", "两种状态的加权平均"],
    ],
    "表 2　吉尔伯特–埃利奥特信道参数",
    [4.0, 5.2, 5.4],
    ["left", "center", "left"],
)

# ---------------------------------------------------------------- 4
h1("4　基准结果")

h2("4.1　帧错误率随信道质量的变化")
body(
    "图 1 给出三种方案的帧错误率随 p 的变化，误差棒为 95% 置信区间。p 从 0.01 增至 0.20 时，"
    "不编码方案由 0.039 升至 0.590，汉明码由 0.0021 升至 0.423，重复码由 0.0012 升至 0.356。"
    "在全部 7 个档位上，重复码的帧错误率最低，汉明码次之，不编码最高。"
)
figure("fig1_fer_vs_p.png", 9.2, "图 1　三种方案的帧错误率随信道翻转概率的变化（95% 置信区间）")
body(
    "p = 0.10 时，三种方案的帧错误率分别为 0.344、0.150 与 0.108；相对不编码，汉明码降至 "
    "43.7%，重复码降至 31.3%。两条编码曲线在低 p 段接近线性下降，在高 p 段趋于饱和，"
    "后者是因为错误位数已接近码长的量级。全部 7 个档位的数值见附录 A 表 A1。"
)

h2("4.2　与解析式的对照")
body(
    "图 2 把仿真点与式（2）至（4）的曲线放在同一坐标系中，三个子图分别对应一种方案。"
    "全部 21 个仿真点都落在曲线上，最大绝对偏差为 0.00073（p = 0.10 的汉明码），相当于 "
    "1.6 个标准误，小于 95% 区间的半宽。"
)
figure("fig2_analytic_vs_sim.png", 12.8, "图 2　仿真帧错误率与解析式的对照（黑色圆点为仿真值）")
body(
    "这一对照的意义不止于数值吻合。由 2.2 节的论证，式（3）对本文的译码器是精确等式，"
    "因此仿真与解析之间的系统性偏离只可能来自实现错误，而不会来自有限样本效应。换言之，"
    "解析式在此充当了可以判定对错的基准，而不是一个宽容的参考。"
)

h2("4.3　码率与可靠性的权衡")
body(
    "图 3 固定 p = 0.10，把帧错误率画在码率轴上。三个点从左到右依次为重复码（R = 0.333，"
    "FER = 0.108）、汉明码（R = 0.571，FER = 0.150）与不编码（R = 1，FER = 0.344）。"
)
figure("fig3_fer_vs_rate.png", 8.8, "图 3　p = 0.10 时帧错误率与码率的关系")
body(
    "重复码的帧错误率最低，但每传输一个信息比特要占用三次信道使用。汉明码用七次信道使用把"
    "错误率降到不编码的 43.7%，在同样的信道资源下完成了更多信息的传输。若以“每次信道使用"
    "换来的可靠性”衡量，汉明码的位置更优；若系统的约束是可靠性优先而带宽充足，则重复码更"
    "合适。两者的信道成本不同，直接相减帧错误率会高估重复码的收益。"
)

h2("4.4　与容量的比较")
body(
    "图 4 给出 C(p) 曲线与三条码率水平线。p = 0.10 时 C = 0.531，低于汉明码的 4/7 = 0.571；"
    "p = 0.05 时 C = 0.714，高于 4/7。由 1 − h_{2}(p) = 4/7 解得 p ≈ 0.088，即 p 超过约 "
    "0.088 后汉明码的码率进入容量之外；重复码的 1/3 码率对应的边界约为 p = 0.174。"
)
figure("fig4_capacity.png", 9.0, "图 4　BSC 容量与三种方案的码率")
body(
    "这一比较需要谨慎解读。容量是存在性命题：它保证存在某个足够长的码，而不保证任一具体短码"
    "可靠。p = 0.10 时汉明码仍有 0.150 的帧错误率而非完全失效，说明短码可以在容量之外工作，"
    "但不能把错误概率压到任意小。反过来说，R < C 也不保证本文这个七位码更好。"
)

# ---------------------------------------------------------------- 5
h1("5　扩展：突发错误与交织")
body(
    "实际信道中的错误往往成串出现。本节把 BSC 换成 Gilbert–Elliott 双状态信道，在保持平均"
    "翻转率不变的前提下考察错误的时间结构对短码的影响。"
)
body(
    "图 5 给出三种条件的结果。汉明码的帧错误率由 0.0102 升至 0.0379，约为原来的 3.7 倍；"
    "重复码由 0.0064 升至 0.0415，约为 6.5 倍；加入深度 16 的交织后，两者分别回到 0.0106 与 "
    "0.0066，与 BSC 条件基本一致。"
)
figure("fig5_burst.png", 9.4, "图 5　突发信道与交织对帧错误率的影响")

body(
    "两个编码方案对突发敏感，原因在于长度约 4 比特的坏状态游程足以在一个七位码字内造成两个"
    "以上错误，或在三个重复位中造成两个错误，恰好落在纠正能力之外。交织把相邻比特分散到 16 个"
    "不同帧，同一次突发在每一帧中最多留下一个错误，于是恢复到独立错误的水平。"
)
body(
    "未编码方案的方向相反。平均翻转率固定时，错误聚簇使被击中的帧数减少，帧错误率由 0.0912 "
    "降到 0.0712。这说明平均错误率不足以刻画信道对短码的影响，错误的时间结构同样重要。同一"
    "组参数下，突发对三种方案的作用方向并不一致，任何“突发总是更差”的笼统说法都不成立。"
)
body(
    "交织并非免费。深度 16 的块交织需要缓存 16 帧，约 112 次信道使用；深度越大，抗突发能力"
    "越强，时延也越大。本文没有扫描交织深度，因此 0.0106 不应视为该信道下的最优值。"
)

# ---------------------------------------------------------------- 6
h1("6　讨论与局限")
body(
    "本文的结论受若干条件限制。信息帧固定为 4 比特，属于短包的极端情形；更长帧（如 40 与 "
    "400 比特）下的帧错误率与比特错误率会分离，本文未做这一方向的实验。编码方案只有单错纠正"
    "的汉明码与三重重复码，没有与能纠正多错的码（如 BCH 或 LDPC）比较，因此“汉明码更有效率”"
    "这一判断只在本文比较的三种方案内成立。"
)
body(
    "信道模型只有 BSC 与两状态 Gilbert–Elliott 模型，二者都是无记忆或一阶记忆的，不能代表"
    "衰落与干扰。式（5）只用于定性说明有限块长的间隙，没有计算具体界值。置信区间只反映抽样"
    "误差，不覆盖模型设定误差。交织深度固定为 16，未做扫描。"
)
# ---------------------------------------------------------------- 7
h1("7　结论")
body(
    "本文在二进制对称信道上对三种四比特帧传输方案做了系统仿真。实测帧错误率与解析式在 95% "
    "置信区间内一致，其中汉明码的解析式对伴随式译码是精确的。重复码的帧错误率最低，但码率"
    "仅为 1/3；汉明码以 0.571 的码率把错误率降到不编码的 43.7%，在码率与可靠性的平面上更"
    "有效率。容量比较表明，p 超过约 0.088 后汉明码的码率已进入容量之外，其 0.150 的帧错误率"
    "由信息论下界决定，而不是实现缺陷。"
)
body(
    "突发实验说明上述结论依赖独立错误的假设。在相同平均翻转率下，突发使两个编码方案的帧错误率"
    "上升 3.7 至 6.5 倍，深度 16 的交织可以将其恢复到 BSC 水平；未编码方案反而因错误聚簇而"
    "略有好转。短包系统的可靠性不能只看平均错误率，还需考虑错误的时间结构与交织带来的时延"
    "代价。后续可以扫描交织深度与帧长，并比较能纠正多错的短码。"
)

# ---------------------------------------------------------------- references
h1("参考文献")
for ref in (
    "[1] Shannon C E. A mathematical theory of communication[J]. Bell System Technical Journal, "
    "1948, 27(3): 379–423; 27(4): 623–656.",
    "[2] Hamming R W. Error detecting and error correcting codes[J]. Bell System Technical "
    "Journal, 1950, 29(2): 147–160.",
    "[3] MacKay D J C. Information Theory, Inference, and Learning Algorithms[M]. Cambridge: "
    "Cambridge University Press, 2003.",
    "[4] Polyanskiy Y, Poor H V, Verdú S. Channel coding rate in the finite blocklength "
    "regime[J]. IEEE Transactions on Information Theory, 2010, 56(5): 2307–2359.",
    "[5] Gilbert E N. Capacity of a burst-noise channel[J]. Bell System Technical Journal, "
    "1960, 39(5): 1253–1265.",
):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.3
    pf.space_after = Pt(3)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    set_font(p.add_run(ref), size=9)

# ---------------------------------------------------------------- appendix
doc.add_page_break()
h1("附录 A　完整基准结果")
body(
    "表 A1 给出图 1 与图 2 对应的全部数值，表 A2 给出图 5 的数值。每格为三个种子合并后的"
    "帧错误率，表 A1 的括号内为 95% Wilson 置信区间。"
)
table(
    ["p", "不编码", "汉明（7,4）", "三重重复"],
    [
        ["0.01", "0.0394 [0.0390, 0.0397]", "0.0021 [0.0019, 0.0023]", "0.0012 [0.0011, 0.0013]"],
        ["0.02", "0.0776 [0.0771, 0.0781]", "0.0078 [0.0074, 0.0082]", "0.0047 [0.0046, 0.0049]"],
        ["0.05", "0.1856 [0.1846, 0.1866]", "0.0443 [0.0435, 0.0451]", "0.0284 [0.0280, 0.0288]"],
        ["0.08", "0.2838 [0.2826, 0.2849]", "0.1022 [0.1015, 0.1030]", "0.0705 [0.0698, 0.0711]"],
        ["0.10", "0.3443 [0.3431, 0.3455]", "0.1504 [0.1495, 0.1513]", "0.1077 [0.1069, 0.1085]"],
        ["0.15", "0.4785 [0.4772, 0.4797]", "0.2838 [0.2827, 0.2850]", "0.2212 [0.2201, 0.2223]"],
        ["0.20", "0.5905 [0.5892, 0.5917]", "0.4234 [0.4221, 0.4246]", "0.3557 [0.3545, 0.3569]"],
    ],
    "表 A1　三种方案在各信道条件下的帧错误率与 95% 置信区间",
    [2.0, 4.5, 4.1, 4.1],
)

body(
    "表 A2 给出第 5 节三种条件的数值，便于复算。三种条件的平均翻转率相同，"
    "差别只在错误的时间结构与发送顺序。"
)
table(
    ["条件", "不编码", "汉明（7,4）", "三重重复"],
    [
        ["BSC（匹配翻转率）", "0.0912", "0.0102", "0.0064"],
        ["突发，不加交织", "0.0712", "0.0379", "0.0415"],
        ["突发 + 交织", "0.0902", "0.0106", "0.0066"],
    ],
    "表 A2　相同平均翻转率下三种条件的帧错误率（20 万帧）",
    [5.2, 3.2, 3.2, 3.2],
    ["left", "center", "center", "center"],
)

# ============================================================================
doc.save(OUT)
print(f"saved: {OUT}")
