"""Test files for the Data AI Studio evaluation: tidy, messy and realistic ones."""
import io, json, os, random, zipfile
import pandas as pd
from openpyxl import Workbook
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from PIL import Image, ImageDraw, ImageFont

os.chdir(os.path.dirname(os.path.abspath(__file__))); D = "files"; os.makedirs(D, exist_ok=True); random.seed(7)
ss = getSampleStyleSheet()
import shutil
for n in os.listdir('seed'): shutil.copy(os.path.join('seed', n), os.path.join(D, n))   # older samples kept as they are

# 1. Messy CSV: title lines, currency text, blank lines, a totals row, mixed dates
rows = ["Acme Retail - Monthly Store Report", "Prepared by Finance, Q1 2026", "",
        "Store,Month,Sales ($),Customers,Returns,Manager"]
stores = ["Downtown", "Airport", "Mall", "Harbor"]; tot = 0
for m, mon in enumerate(["Jan-2026", "2026-02-15", "03/15/2026"]):
    for s in stores:
        v = 10000 + 2500 * stores.index(s) + 700 * m; tot += v
        rows.append(f'{s},{mon},"${v:,}",{200 + 10*m + stores.index(s)},{3 + m},{"" if s=="Mall" else "J. Doe"}')
    rows.append("")
rows.append(f'TOTAL,,"${tot:,}",,,')
open(f"{D}/messy_store_report.csv", "w").write("\n".join(rows) + "\n")
MESSY_TOTAL = tot

# 2. European CSV
open(f"{D}/euro_prices.csv", "w").write("Produkt;Preis;Menge;Datum\n" + "".join(f"Artikel {i};{i*3},50;{i};{i:02d}.01.2026\n" for i in range(1, 13)))

# 3. Excel: two sheets, header on row 3, notes sheet first
wb = Workbook(); n = wb.active; n.title = "Notes"; n["A1"] = "Survey of 2026 interns"; n["A2"] = "Source: HR"
s = wb.create_sheet("Data"); s["A1"] = "Intern survey results"; s.append([]); s.append(["Name", "Department", "Hours", "Rating", "Start date"])
deps = ["Analytics", "Ops", "Sales"]
for i in range(30): s.append([f"Intern {i}", deps[i % 3], 20 + (i * 7) % 21, round(3 + (i % 5) * 0.4, 1), pd.Timestamp("2026-06-01") + pd.Timedelta(days=i)])
wb.save(f"{D}/interns.xlsx")

# 4. Realistic WES course-by-course: drawn table, wrapped titles, term column, two institutions
def wes(path, wrap=True):
    doc = SimpleDocTemplate(path, pagesize=letter); st = []
    st += [Paragraph("WORLD EDUCATION SERVICES", ss["Title"]), Paragraph("Course-by-Course Evaluation Report", ss["Heading2"]),
           Paragraph("Reference No: 1234567/ab  Date: 11/02/2026", ss["Normal"]), Paragraph("Name of Applicant: FNU Sahil", ss["Normal"]),
           Paragraph("U.S. Equivalency Summary: Bachelor's degree. GPA 3.62", ss["Normal"]), Spacer(1, 12),
           Paragraph("Tata Institute of Social Sciences — Bachelor of Science (Analytics and Sustainability Studies)", ss["Heading3"])]
    data = [["Year", "Course Title", "U.S. Credits", "U.S. Grades"]]
    courses = [("2023-24", "Introduction to Sociology and Social Theory for Development Practice", 3.0, "A"),
               ("2023-24", "Mathematics for Social Sciences I", 4.0, "A-"), ("2023-24", "Environmental Studies", 2.0, "B+"),
               ("2023-24", "Communication Skills", 1.0, "P"), ("2024-25", "Statistics and Probability", 4.0, "A"),
               ("2024-25", "Geographic Information Systems: Concepts and Applications", 3.0, "A"), ("2024-25", "Microeconomics", 3.0, "B"),
               ("2024-25", "Field Work Practicum", 6.0, "A-"), ("2025-26", "Econometrics", 4.0, "A"), ("2025-26", "Climate Change and Sustainability", 3.0, "A"),
               ("2025-26", "Research Project (Thesis)", 8.0, "A"), ("2025-26", "Machine Learning for Social Data", 3.0, "B+")]
    for y, c, cr, g in courses: data.append([y, Paragraph(c, ss["Normal"]) if wrap else c, f"{cr:.2f}", g])
    data.append(["", "Total Credits", f"{sum(c[2] for c in courses):.2f}", ""])
    t = Table(data, colWidths=[60, 260, 80, 70]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    st += [t, Spacer(1, 12), Paragraph("Grade Point Average: 3.62. Credits shown are U.S. semester credits.", ss["Normal"])]
    doc.build(st); return sum(c[2] for c in courses)
WES_TOTAL = wes(f"{D}/wes_real.pdf")

# 5. Invoice PDF
c = canvas.Canvas(f"{D}/invoice.pdf", pagesize=letter); y = 740
for l in ["BRIGHT CLOUD SUPPLIES LLC", "Invoice #INV-2026-0412", "Bill to: Sahil Lab, Baltimore MD", "Date: 12/01/2026   Due: 12/31/2026", ""]: c.drawString(60, y, l); y -= 18
c.drawString(60, y, "Item"); c.drawString(300, y, "Qty"); c.drawString(360, y, "Unit price"); c.drawString(460, y, "Amount"); y -= 18
items = [("Laptop stand", 3, 45.00), ("USB-C hub", 5, 29.99), ("Monitor 27in", 2, 219.50), ("Keyboard", 4, 59.00), ("Cables pack", 10, 7.25)]
for it, q, u in items:
    c.drawString(60, y, it); c.drawString(300, y, str(q)); c.drawString(360, y, f"${u:,.2f}"); c.drawString(460, y, f"${q*u:,.2f}"); y -= 18
sub = sum(q*u for _, q, u in items); tax = round(sub * 0.06, 2)
for l, v in [("Subtotal", sub), ("Tax (6%)", tax), ("Total due", sub + tax)]: c.drawString(360, y, l); c.drawString(460, y, f"${v:,.2f}"); y -= 18
c.save(); INVOICE_TOTAL = sub + tax

# 6. Long report PDF with no table (8 pages)
c = canvas.Canvas(f"{D}/long_report.pdf", pagesize=letter)
for pg in range(8):
    y = 740; c.drawString(60, y, f"Section {pg+1}: Urban heat and trees in Baltimore"); y -= 24
    for k in range(30):
        c.drawString(60, y, f"Paragraph {k}: Neighbourhood {pg*30+k} saw canopy of {10+k}% and afternoon heat {30+k%5} C in July."); y -= 20
    c.showPage()
c.save()

# 7. Scanned (image-only) PDF of a table
img = Image.new("RGB", (1240, 900), "white"); d = ImageDraw.Draw(img)
try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
except Exception: f = ImageFont.load_default()
lines = ["Quarterly Sales", "Quarter   Region   Sales", "Q1   North   1200", "Q2   North   1500", "Q3   North   1700", "Q4   North   2100"]
for i, l in enumerate(lines): d.text((80, 60 + i * 70), l, fill="black", font=f)
img.save(f"{D}/table_photo.png"); img.save(f"{D}/scanned.pdf")

# 8. A picture with no text
pic = Image.new("RGB", (600, 400), (120, 180, 230)); ImageDraw.Draw(pic).ellipse((200, 100, 400, 300), fill=(250, 220, 60)); pic.save(f"{D}/sunny.jpg")

# 9. Word file with a table inside
doc = Document(); doc.add_heading("Team budget 2027", 1); doc.add_paragraph("Approved by the board on 2 December 2026.")
t = doc.add_table(rows=1, cols=3); t.rows[0].cells[0].text = "Team"; t.rows[0].cells[1].text = "Budget"; t.rows[0].cells[2].text = "Headcount"
for tm, bdg, hc in [("Research", "$120,000", "4"), ("Design", "$80,000", "3"), ("Data", "$150,000", "5"), ("Ops", "$60,000", "2")]:
    r = t.add_row().cells; r[0].text = tm; r[1].text = bdg; r[2].text = hc
doc.save(f"{D}/budget.docx")

# 10. JSON nested
json.dump({"generated": "2026-12-01", "orders": [{"id": i, "customer": {"name": f"C{i%7}", "city": ["Baltimore", "Austin", "Denver"][i % 3]}, "total": 20 + i * 3.5, "items": i % 4 + 1} for i in range(40)]}, open(f"{D}/orders.json", "w"))

# 11. Empty-ish files
open(f"{D}/header_only.csv", "w").write("a,b,c\n"); open(f"{D}/blank.txt", "w").write("")

# 12. Large CSV
big = pd.DataFrame({"date": pd.date_range("2020-01-01", periods=200000, freq="15min"), "sensor": [f"S{i%20}" for i in range(200000)],
                    "temp": [20 + (i % 96) / 10 + random.random() for i in range(200000)]}); big.to_csv(f"{D}/sensors_big.csv", index=False)

# 13. Stata
pd.DataFrame({"hh_id": range(50), "village": [f"V{i%5}" for i in range(50)], "income": [1000 + 37 * i for i in range(50)], "female_head": [i % 2 for i in range(50)]}).to_stata(f"{D}/households.dta", write_index=False)

# 14. Zip holding the WES PDF and a CSV, and zip of only images
with zipfile.ZipFile(f"{D}/application_docs.zip", "w") as z: z.write(f"{D}/wes_real.pdf", "docs/WES report.pdf"); z.write(f"{D}/invoice.pdf", "docs/invoice.pdf")

# 15. UTF-16 Excel-export CSV with BOM
open(f"{D}/utf16_export.csv", "w", encoding="utf-16").write("City\tPopulation\nBaltimore\t565239\nAustin\t979882\nDenver\t715522\n")

json.dump({"MESSY_TOTAL": MESSY_TOTAL, "WES_TOTAL": WES_TOTAL, "INVOICE_TOTAL": round(INVOICE_TOTAL, 2), "INVOICE_SUB": round(sub, 2)}, open("expected.json", "w"))
print(open("expected.json").read()); print(sorted(os.listdir(D)))
