from io import BytesIO
from datetime import datetime


def exportar_xlsx(titulo: str, colunas: list[str], linhas: list[list]) -> BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    wb = Workbook()
    ws = wb.active
    ws.title = titulo.replace('/', '-').replace(':', '-')[:31]

    # Cores Movisat
    COR_HEADER = "00AEEF"
    COR_ALT    = "EBF7FD"

    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Título
    ws.merge_cells(f"A1:{chr(64+len(colunas))}1")
    t = ws["A1"]
    t.value = f"{titulo}  —  {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    t.font = Font(bold=True, size=13, color="1A1A2E")
    t.alignment = Alignment(horizontal="center")

    # Cabeçalho
    for col, nome in enumerate(colunas, 1):
        c = ws.cell(row=2, column=col, value=nome)
        c.font = Font(bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor=COR_HEADER)
        c.alignment = Alignment(horizontal="center")
        c.border = border

    # Dados
    for i, linha in enumerate(linhas, 3):
        fill = PatternFill("solid", fgColor=COR_ALT) if i % 2 == 0 else None
        for col, val in enumerate(linha, 1):
            c = ws.cell(row=i, column=col, value=val)
            c.alignment = Alignment(horizontal="left")
            c.border = border
            c.font = Font(size=9)
            if fill:
                c.fill = fill

    # Auto width — skip merged cells (title row)
    from openpyxl.cell.cell import MergedCell
    for col in ws.columns:
        cells = [c for c in col if not isinstance(c, MergedCell)]
        if not cells:
            continue
        max_len = max((len(str(c.value or "")) for c in cells), default=10)
        ws.column_dimensions[cells[0].column_letter].width = min(max_len + 4, 40)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def exportar_pdf(titulo: str, colunas: list[str], linhas: list[list]) -> BytesIO:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    buf = BytesIO()
    orientacao = landscape(A4) if len(colunas) > 5 else A4
    doc = SimpleDocTemplate(buf, pagesize=orientacao,
                            leftMargin=15*mm, rightMargin=15*mm,
                            topMargin=15*mm, bottomMargin=15*mm)

    styles = getSampleStyleSheet()
    COR_BLUE  = colors.HexColor("#00AEEF")
    COR_DARK  = colors.HexColor("#1A1A2E")
    COR_ALT   = colors.HexColor("#EBF7FD")
    COR_WHITE = colors.white

    titulo_style = ParagraphStyle("titulo", parent=styles["Title"],
                                  textColor=COR_DARK, fontSize=14, spaceAfter=4)
    sub_style    = ParagraphStyle("sub", parent=styles["Normal"],
                                  textColor=colors.grey, fontSize=8, spaceAfter=12)

    elements = [
        Paragraph(titulo, titulo_style),
        Paragraph(f"Gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}", sub_style),
        Spacer(1, 4),
    ]

    data = [colunas] + [[str(v) if v is not None else "—" for v in row] for row in linhas]
    col_w = (orientacao[0] - 30*mm) / len(colunas)

    table = Table(data, colWidths=[col_w]*len(colunas), repeatRows=1)
    ts = TableStyle([
        ("BACKGROUND",  (0,0), (-1,0),  COR_BLUE),
        ("TEXTCOLOR",   (0,0), (-1,0),  COR_WHITE),
        ("FONTNAME",    (0,0), (-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0),  9),
        ("ALIGN",       (0,0), (-1,0),  "CENTER"),
        ("FONTSIZE",    (0,1), (-1,-1), 8),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [COR_WHITE, COR_ALT]),
        ("GRID",        (0,0), (-1,-1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",  (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1), 4),
    ])
    table.setStyle(ts)
    elements.append(table)

    doc.build(elements)
    buf.seek(0)
    return buf
