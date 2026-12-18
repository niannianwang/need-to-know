from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
import sys, os

OUT = sys.argv[1]
W, H = letter
NAME = "Jordan Lee"
PHONE = "(412) 555-0147"
ADDR = "4821 Maple Hollow Rd, Apt 3B, Pittsburgh, PA 15213"
EMAIL = "jordan.lee.sample@example.com"
SSN = "000-12-3456"


def page(c, title):
    c.saveState()
    c.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.12))
    c.setFont("Helvetica-Bold", 70)
    c.translate(W / 2, H / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, "SAMPLE / DEMO")
    c.restoreState()
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.grey)
    c.drawString(40, 20, "FICTIONAL SAMPLE DOCUMENT FOR HACKATHON DEMO. Not a valid record. All people, numbers and institutions are invented.")
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, H - 60, title)


def lines(c, y, rows, font="Helvetica", size=10, lead=14, x=50):
    c.setFont(font, size)
    for r in rows:
        c.drawString(x, y, r)
        y -= lead
    return y


def resume():
    c = canvas.Canvas(os.path.join(OUT, "resume_jordan_lee.pdf"), pagesize=letter)
    page(c, NAME)
    y = lines(c, H - 80, [f"{PHONE}  |  {EMAIL}", ADDR])
    sections = [
        ("EDUCATION", ["Sample State University, B.S. Computer Science, 2025", "GPA 3.7, Dean's List"]),
        ("EXPERIENCE", [
            "Software Intern, Example Logistics Co., Summer 2024",
            "  Built a Python service that cut daily report time from 2 hours to 10 minutes",
            "  Wrote integration tests that raised coverage from 40% to 78%",
            "Teaching Assistant, Intro to Programming, 2023 to 2025",
            "  Ran weekly labs for 60 students and held office hours",
        ]),
        ("PROJECTS", [
            "Campus Ride Share: Flask app matching 300+ students for weekend rides",
            "Budget Bot: Telegram bot that categorizes spending from bank CSV exports",
        ]),
        ("SKILLS", ["Python, Java, SQL, Flask, Git, Docker, AWS basics"]),
    ]
    y -= 10
    for head, rows in sections:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, head)
        y = lines(c, y - 16, rows) - 8
    c.save()


def bank():
    c = canvas.Canvas(os.path.join(OUT, "bank_statements_oct_dec.pdf"), pagesize=letter)
    months = [
        ("October 2026", 3150.22, [("10/01", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00), ("10/03", "Rent Payment", -1400.00), ("10/09", "Grocery Mart", -86.41), ("10/15", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00), ("10/18", "Coffee House", -6.75), ("10/22", "Electric Utility", -72.10), ("10/28", "Phone Bill", -45.00)]),
        ("November 2026", 0, [("11/01", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00), ("11/03", "Rent Payment", -1400.00), ("11/07", "Grocery Mart", -112.30), ("11/15", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00), ("11/20", "Bookstore", -38.99), ("11/22", "Electric Utility", -80.44), ("11/28", "Phone Bill", -45.00)]),
        ("December 2026", 0, [("12/01", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00), ("12/03", "Rent Payment", -1400.00), ("12/06", "Grocery Mart", -94.18), ("12/12", "Gift Shop", -64.00), ("12/15", "Payroll Deposit EXAMPLE LOGISTICS", 2600.00)]),
    ]
    bal = 3150.22
    for m, _, tx in months:
        page(c, "Sample Federal Credit Union (fictional)")
        y = lines(c, H - 85, [
            f"Statement period: {m}",
            f"Account holder: {NAME}",
            f"Mailing address: {ADDR}",
            "Account number: 0000-4417-9920-0000 (fake)",
            "Routing number: 000000000 (fake)",
            f"SSN on file: {SSN} (invalid by design)",
        ])
        y -= 10
        c.setFont("Helvetica-Bold", 10)
        c.drawString(50, y, "Date"); c.drawString(110, y, "Description"); c.drawRightString(450, y, "Amount"); c.drawRightString(540, y, "Balance")
        y -= 16
        c.setFont("Helvetica", 10)
        c.drawString(110, y, "Opening balance"); c.drawRightString(540, y, f"{bal:,.2f}")
        y -= 14
        for d, desc, amt in tx:
            bal += amt
            c.drawString(50, y, d); c.drawString(110, y, desc)
            c.drawRightString(450, y, f"{amt:,.2f}"); c.drawRightString(540, y, f"{bal:,.2f}")
            y -= 14
        c.showPage()
    c.save()


def passport():
    c = canvas.Canvas(os.path.join(OUT, "passport_info_SPECIMEN.pdf"), pagesize=letter)
    page(c, "Travel Document Details (SPECIMEN, not a government document)")
    c.setStrokeColor(colors.grey)
    c.rect(50, H - 330, 500, 230)
    c.rect(70, H - 300, 110, 140)
    c.setFont("Helvetica", 9)
    c.drawCentredString(125, H - 235, "[no photo]")
    lines(c, H - 130, [
        "Document type: SPECIMEN travel document",
        "Issuing country: Republic of Sampleland (fictional)",
        "Document no.: X00000000",
        f"Surname: LEE    Given names: JORDAN",
        "Date of birth: 01 JAN 2000",
        "Place of birth: Sample City",
        "Date of issue: 15 MAR 2022",
        "Date of expiry: 14 MAR 2032",
        f"Home address on file: {ADDR}",
        f"Emergency contact phone: {PHONE}",
    ], x=200)
    c.save()


def lease():
    c = canvas.Canvas(os.path.join(OUT, "apartment_application_rent_info.pdf"), pagesize=letter)
    page(c, "Apartment Listing and Application Requirements (fictional)")
    lines(c, H - 90, [
        "Property: Oakview Commons, Unit 5C, Pittsburgh, PA (fictional)",
        "Monthly rent: $1,550",
        "Lease term: 12 months starting February 1, 2027",
        "",
        "Applicant requirements:",
        "  Gross monthly income must be at least 3x monthly rent ($4,650)",
        "  Provide proof of income for the last 3 months",
        "  No pets over 25 lb",
        "",
        "Landlord contact: leasing@oakview.example.com",
    ])
    c.save()


def notes():
    with open(os.path.join(OUT, "personal_notes.txt"), "w") as f:
        f.write(
            "SAMPLE FILE FOR DEMO. This should never leave the vault.\n\n"
            "wifi password: sample-wifi-123\n"
            "gift ideas for mom: scarf, tea set\n"
            "doctor appt moved to Jan 9\n"
            f"SSN (fake): {SSN}\n"
        )


for fn in (resume, bank, passport, lease, notes):
    fn()
print("done")
