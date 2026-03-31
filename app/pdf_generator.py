from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from io import BytesIO

def generate_optimized_pdf(resume_text, improved_summary, fields):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 40

    c.drawString(40, y, f"Name: {fields.get('name', '')}")
    y -= 20
    c.drawString(40, y, f"Email: {fields.get('email', '')}")
    y -= 20
    c.drawString(40, y, f"Phone: {fields.get('phone', '')}")
    y -= 20
    c.drawString(40, y, f"Experience: {fields.get('experience_years', '')} years")
    y -= 20
    c.drawString(40, y, f"Skills: {', '.join(fields.get('skills', []))}")
    y -= 30

    c.drawString(40, y, "Improved Summary:")
    y -= 20

    # Simple line wrapping (truncate long lines)
    for line in improved_summary.split('\n'):
        if y < 40:
            c.showPage()
            y = height - 40
        # Write line (cut at 80 chars for demo)
        wrapped = line[:80]
        c.drawString(40, y, wrapped)
        y -= 15

    c.save()
    buffer.seek(0)
    return buffer.getvalue()