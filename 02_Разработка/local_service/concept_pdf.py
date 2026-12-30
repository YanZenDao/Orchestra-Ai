"""Render the saved Qwen concept as a readable, Cyrillic PDF attachment."""
import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def markup(text):
    value=escape(text.strip()).replace('`','')
    value=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',value)
    return value.replace('\n','<br/>')


def render(draft):
    fonts=Path.home()/'Library/Fonts'
    regular=fonts/'Inter-Regular.ttf';bold=fonts/'Inter-Bold.ttf'
    if not regular.exists() or not bold.exists():
        regular=Path('/System/Library/Fonts/Supplemental/Arial.ttf');bold=Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf')
    pdfmetrics.registerFont(TTFont('ConceptRegular',str(regular)))
    pdfmetrics.registerFont(TTFont('ConceptBold',str(bold)))
    pdfmetrics.registerFontFamily('ConceptRegular',normal='ConceptRegular',bold='ConceptBold',italic='ConceptRegular',boldItalic='ConceptBold')
    ink=colors.HexColor('#242424');muted=colors.HexColor('#606060');red=colors.HexColor('#d50000')
    body=ParagraphStyle('ConceptBody',fontName='ConceptRegular',fontSize=10.5,leading=15,textColor=ink,spaceAfter=6,splitLongWords=True)
    heading=ParagraphStyle('ConceptHeading',parent=body,fontName='ConceptBold',fontSize=13,leading=18,spaceBefore=13,spaceAfter=6,keepWithNext=True)
    title=ParagraphStyle('ConceptTitle',parent=heading,fontSize=20,leading=26,spaceBefore=0,spaceAfter=13)
    bullet=ParagraphStyle('ConceptBullet',parent=body,leftIndent=13,firstLineIndent=-10)
    out=BytesIO();doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=48,rightMargin=48,topMargin=60,bottomMargin=50,title=draft['title'],author='Уралмедиас · Оркестр AI',invariant=1)
    story=[Paragraph(markup(draft['title']),title)]
    lines=draft['body'].splitlines();i=0
    while i<len(lines):
        line=lines[i].strip();i+=1
        if not line:continue
        if re.fullmatch(r'[-*_]{3,}',line):
            story.append(Spacer(1,5));continue
        if line.startswith('|') and i<len(lines) and re.fullmatch(r'[| :\-]+',lines[i].strip()) and '-' in lines[i]:
            split=lambda row:[cell.strip() for cell in row.strip().strip('|').split('|')]
            headers=split(line);i+=1;rows=[headers]
            while i<len(lines) and lines[i].strip().startswith('|'):
                rows.append(split(lines[i]));i+=1
            width=A4[0]-96;columns=len(headers)
            if columns and all(len(row)==columns for row in rows):
                cell=ParagraphStyle('ConceptCell',parent=body,fontSize=9,leading=12,spaceAfter=0)
                matrix=[[Paragraph(markup(value),cell) for value in row] for row in rows]
                table=Table(matrix,colWidths=[width/columns]*columns,repeatRows=1,hAlign='LEFT')
                table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#d9d9d9')),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
                story.extend([table,Spacer(1,8)]);continue
            for row in rows:story.append(Paragraph(markup(' · '.join(row)),body))
            continue
        match=re.match(r'^#{1,6}\s+(.+)$',line)
        if match:story.append(Paragraph(markup(match[1]),heading))
        elif re.match(r'^[-*•]\s+',line):story.append(Paragraph('• '+markup(re.sub(r'^[-*•]\s+','',line)),bullet))
        elif re.match(r'^\d+[.)]\s+',line):story.append(Paragraph(markup(line),bullet))
        else:story.append(Paragraph(markup(line),body))
    for label,key in [('Основания','basis'),('Ограничения','limits')]:
        values=draft.get(key,[])
        if values:
            story.append(Paragraph(label,heading));story.extend(Paragraph('• '+markup(str(value)),bullet) for value in values)
    def decorate(canvas,doc):
        width,height=A4;canvas.setFont('ConceptBold',9);canvas.setFillColor(red);canvas.drawString(48,height-33,'УРАЛМЕДИАС')
        canvas.setStrokeColor(colors.HexColor('#dddddd'));canvas.line(48,height-43,width-48,height-43);canvas.line(48,36,width-48,36)
        canvas.setFont('ConceptRegular',8);canvas.setFillColor(muted);canvas.drawString(48,23,'Оркестр AI · Концепт решения');canvas.drawRightString(width-48,23,str(doc.page))
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate);return out.getvalue()
