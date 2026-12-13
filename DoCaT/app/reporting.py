"""PDF en memoria. Se escapa texto del usuario antes de crear Paragraphs."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .config import ROOT


def build_report(pet):
    if "DoCaT" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DoCaT", str(ROOT / "assets/fonts/DejaVuSans.ttf")))
    buffer = BytesIO()
    text = ParagraphStyle("body", fontName="DoCaT", fontSize=10, leading=15, spaceAfter=10)
    title = ParagraphStyle("title", parent=text, fontSize=22, leading=28, textColor=colors.HexColor("#102E39"))
    story = [Paragraph("DoCaT | Ficha de rescate", title), Spacer(1, 12),
             Image(str(ROOT / f"assets/{pet['photo']}.png"), width=100, height=100)]
    labels = [("Mascota", "name"), ("Estado", "status"), ("Zona o barrio", "area"),
              ("Cuidados médicos y dieta", "medical_notes"), ("Comportamiento", "behavior_notes"),
              ("Contacto principal", "contact_name"), ("Teléfono", "phone"),
              ("Contacto alternativo", "alternate_name"), ("Teléfono alternativo", "alternate_phone")]
    for label, field in labels:
        value = pet.get(field) or "No informado"
        story.append(Paragraph(escape(label) + ": " + escape(str(value)).replace("\n", "<br/>"), text))
    def footer(canvas, document):
        canvas.setFillColor(colors.HexColor("#516B70"))
        canvas.setFont("DoCaT", 8)
        canvas.drawString(48, 32, "Datos de rescate proporcionados por el dueño; vigentes al momento de la descarga.")
        canvas.drawRightString(A4[0] - 48, 20, str(document.page))
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=48, rightMargin=48,
                      topMargin=48, bottomMargin=58, title="DoCaT - Ficha de rescate",
                      author="DoCaT by Bongustec").build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
