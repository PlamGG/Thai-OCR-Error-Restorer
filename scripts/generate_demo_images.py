"""
High-Resolution Document Image Generator for DuckerOCR-Restore-Thai
Renders 5 realistic document assets matching exact Ground Truth specifications.
"""

import os
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = "Thai-OCR-Error-Restorer/docs/demo_samples"
os.makedirs(OUTPUT_DIR, exist_ok=True)

FONT_TAHOMA = "C:/Windows/Fonts/tahoma.ttf"
FONT_TAHOMA_BOLD = "C:/Windows/Fonts/tahomabd.ttf"
FONT_LEELAWADEE = "C:/Windows/Fonts/leelawad.ttf"
FONT_ANGSANA = "C:/Windows/Fonts/angsana.ttc"


# ------------------------------------------------------------------------------
# 1. Sample 1: Thermal Retail Receipt (Bilingual)
# ------------------------------------------------------------------------------
def create_sample1_receipt():
    width, height = 750, 950
    img = Image.new("RGB", (width, height), color="#fcfcfc")
    draw = ImageDraw.Draw(img)

    f_bold = ImageFont.truetype(FONT_TAHOMA_BOLD, 28)
    f_sub = ImageFont.truetype(FONT_TAHOMA, 20)
    f_body = ImageFont.truetype(FONT_TAHOMA, 22)
    f_price = ImageFont.truetype(FONT_TAHOMA_BOLD, 24)

    # Header
    draw.text((width // 2, 60), "บริษัท ซีพี ออลล์ จำกัด (มหาชน)", fill="#1e293b", font=f_bold, anchor="mt")
    draw.text((width // 2, 105), "CP ALL PUBLIC COMPANY LIMITED", fill="#64748b", font=f_sub, anchor="mt")
    draw.text((width // 2, 140), "สาขา 01244 ถ.สีลม แขวงสุริยวาส เขตบางรัก กทม.", fill="#334155", font=f_sub, anchor="mt")
    draw.text((width // 2, 175), "TAX ID: 0107542000011  •  POS #02", fill="#475569", font=f_sub, anchor="mt")

    # Dashed divider
    draw.line([(50, 220), (width - 50, 220)], fill="#94a3b8", width=2)

    # Receipt Body Items
    draw.text((60, 260), "รายการสินค้า (ITEMS)", fill="#475569", font=f_sub)
    draw.text((width - 60, 260), "จำนวนเงิน (BAHT)", fill="#475569", font=f_sub, anchor="ra")

    draw.text((60, 310), "1. กาแฟออลล์คาเฟ่ เย็น 45.00 บาท", fill="#0f172a", font=f_body)
    draw.text((width - 60, 310), "45.00", fill="#0f172a", font=f_body, anchor="ra")

    draw.line([(50, 420), (width - 50, 420)], fill="#cbd5e1", width=1)

    # Totals
    draw.text((60, 460), "ยอดรวมทั้งสิ้น (TOTAL)", fill="#0f172a", font=f_bold)
    draw.text((width - 60, 460), "45.00", fill="#0f172a", font=f_bold, anchor="ra")

    draw.text((60, 520), "รวมเงิน 45.00 บาท (VAT 7% รวมแล้ว 2.94 บาท)", fill="#1e293b", font=f_price)

    draw.line([(50, 590), (width - 50, 590)], fill="#94a3b8", width=2)
    draw.text((width // 2, 640), "*** ขอบคุณที่ใช้บริการ / THANK YOU ***", fill="#64748b", font=f_sub, anchor="mt")

    out_path = os.path.join(OUTPUT_DIR, "sample1_receipt_thermal.jpg")
    img.save(out_path, quality=95)
    print("Saved:", out_path)


# ------------------------------------------------------------------------------
# 2. Sample 2: Corporate B2B Tax Invoice (Bilingual)
# ------------------------------------------------------------------------------
def create_sample2_invoice():
    width, height = 1100, 1150
    img = Image.new("RGB", (width, height), color="#ffffff")
    draw = ImageDraw.Draw(img)

    f_title = ImageFont.truetype(FONT_TAHOMA_BOLD, 34)
    f_bold = ImageFont.truetype(FONT_TAHOMA_BOLD, 24)
    f_reg = ImageFont.truetype(FONT_TAHOMA, 22)
    f_sub = ImageFont.truetype(FONT_TAHOMA, 19)

    # Frame
    draw.rectangle([(40, 40), (width - 40, height - 40)], outline="#cbd5e1", width=2)

    # Header Box
    draw.text((60, 65), "INVOICE / TAX INVOICE (ORIGINAL)", fill="#0f172a", font=f_title)
    draw.text((60, 115), "ใบเสร็จรับเงิน / ใบกำกับภาษี (ต้นฉบับ)", fill="#475569", font=f_reg)

    draw.text((width - 60, 75), "เลขที่ / NO: INV-2026-0892", fill="#334155", font=f_bold, anchor="ra")
    draw.text((width - 60, 115), "วันที่ / DATE: 18/11/2026", fill="#64748b", font=f_sub, anchor="ra")

    draw.line([(40, 160), (width - 40, 160)], fill="#0284c7", width=3)

    # Company Section
    draw.text((60, 190), "บริษัท ดั๊กเกอร์ เทคโนโลยี จำกัด", fill="#0f172a", font=f_bold)
    draw.text((60, 230), "Ducker Technology Co., Ltd.", fill="#64748b", font=f_sub)
    draw.text((60, 265), "เลขประจำตัวผู้เสียภาษีอากร: 0105558091234", fill="#1e293b", font=f_bold)
    draw.text((60, 305), "อาคารเทคทาวเวอร์ ชั้น 18 ถนนพระราม 9 แขวงห้วยขวาง เขตห้วยขวาง กทม. 10310", fill="#475569", font=f_sub)

    # Table Header
    y_table = 380
    draw.rectangle([(60, y_table), (width - 60, y_table + 45)], fill="#f1f5f9", outline="#94a3b8", width=1)
    draw.text((80, y_table + 10), "ลำดับ (No.)", fill="#1e293b", font=f_bold)
    draw.text((220, y_table + 10), "รายการ (Description)", fill="#1e293b", font=f_bold)
    draw.text((width - 80, y_table + 10), "จำนวนเงิน (Amount)", fill="#1e293b", font=f_bold, anchor="ra")

    # Table Row
    y_row = 450
    draw.text((90, y_row), "1", fill="#0f172a", font=f_reg)
    draw.text((220, y_row), "ค่าบริการระบบคลาวด์ (Cloud Server Hosting) 15,000.00 บาท", fill="#0f172a", font=f_bold)
    draw.text((width - 80, y_row), "15,000.00", fill="#0f172a", font=f_reg, anchor="ra")

    draw.line([(60, 680), (width - 60, 680)], fill="#cbd5e1", width=1)

    # Summary Box
    y_sum = 720
    draw.text((width - 450, y_sum), "มูลค่าก่อนภาษี (Subtotal):", fill="#475569", font=f_reg)
    draw.text((width - 80, y_sum), "15,000.00 บาท", fill="#0f172a", font=f_reg, anchor="ra")

    draw.text((width - 450, y_sum + 50), "ภาษีมูลค่าเพิ่ม (VAT 7%): 1,050.00 บาท", fill="#0f172a", font=f_bold)
    draw.text((width - 80, y_sum + 50), "1,050.00 บาท", fill="#0f172a", font=f_bold, anchor="ra")

    draw.rectangle([(width - 500, y_sum + 105), (width - 60, y_sum + 165)], fill="#f8fafc", outline="#0284c7", width=2)
    draw.text((width - 480, y_sum + 120), "ยอดรวมสุทธิ (Grand Total): 16,050.00 บาท", fill="#0369a1", font=f_bold)

    out_path = os.path.join(OUTPUT_DIR, "sample2_tax_invoice.jpg")
    img.save(out_path, quality=95)
    print("Saved:", out_path)


# ------------------------------------------------------------------------------
# 3. Sample 3: Official Government Memo (TH Sarabun PSK Style)
# ------------------------------------------------------------------------------
def create_sample3_gov_memo():
    width, height = 1100, 1150
    img = Image.new("RGB", (width, height), color="#fbfbf9")
    draw = ImageDraw.Draw(img)

    f_garuda = ImageFont.truetype(FONT_ANGSANA, 48)
    f_title = ImageFont.truetype(FONT_ANGSANA, 52)
    f_header = ImageFont.truetype(FONT_ANGSANA, 38)
    f_body = ImageFont.truetype(FONT_ANGSANA, 34)

    # Garuda symbol representation
    draw.text((width // 2, 70), "ตราครุฑ", fill="#1e293b", font=f_garuda, anchor="mt")

    # Title: บันทึกข้อความ
    draw.text((width // 2, 140), "บันทึกข้อความ", fill="#000000", font=f_title, anchor="mt")

    # Header details
    draw.text((100, 220), "ส่วนราชการ", fill="#000000", font=f_header)
    draw.text((260, 225), "สำนักงานปลัดกระทรวง กองการเจ้าหน้าที่ โทร. ๐ ๒๒๒๒ ๑๒๓๔", fill="#1e293b", font=f_body)

    draw.text((100, 280), "ที่", fill="#000000", font=f_header)
    draw.text((140, 285), "มท ๐๒๐๑.๓/ว ๑๔๕๒", fill="#1e293b", font=f_body)
    draw.text((width // 2 + 50, 280), "วันที่", fill="#000000", font=f_header)
    draw.text((width // 2 + 130, 285), "๑๘ พฤศจิกายน ๒๕๖๙", fill="#1e293b", font=f_body)

    draw.text((100, 340), "เรื่อง", fill="#000000", font=f_header)
    draw.text((180, 345), "แนวทางปฏิบัติในการพัฒนาบุคลากรภาครัฐ", fill="#000000", font=f_header)

    draw.line([(100, 410), (width - 100, 410)], fill="#000000", width=2)

    # Body
    draw.text((100, 440), "เรียน  หัวหน้าส่วนราชการทุกสำนัก/กอง", fill="#000000", font=f_header)

    draw.text(
        (160, 520),
        "บันทึกข้อความ ส่วนราชการ กองการเจ้าหน้าที่ สำนักงานปลัดกระทรวง\n"
        "เรื่อง แนวทางปฏิบัติในการพัฒนาบุคลากรภาครัฐ\n"
        "เรียน หัวหน้าส่วนราชการทุกสำนัก/กอง",
        fill="#0f172a",
        font=f_body,
        spacing=18,
    )

    out_path = os.path.join(OUTPUT_DIR, "sample3_gov_memo.jpg")
    img.save(out_path, quality=95)
    print("Saved:", out_path)


# ------------------------------------------------------------------------------
# 4. Sample 4: Modern Loopless Signage (Advertising Banner)
# ------------------------------------------------------------------------------
def create_sample4_signage():
    width, height = 1200, 800
    img = Image.new("RGB", (width, height), color="#0f172a")
    draw = ImageDraw.Draw(img)

    f_hero = ImageFont.truetype(FONT_LEELAWADEE, 42)
    f_sub = ImageFont.truetype(FONT_LEELAWADEE, 32)
    f_badge = ImageFont.truetype(FONT_LEELAWADEE, 26)

    # Gradient border card
    draw.rounded_rectangle([(40, 40), (width - 40, height - 40)], radius=24, outline="#38bdf8", width=3, fill="#1e293b")

    # Badge
    draw.rounded_rectangle([(80, 80), (320, 135)], radius=12, fill="#0284c7")
    draw.text((200, 95), "SPECIAL OFFER", fill="#ffffff", font=f_badge, anchor="mt")

    # Main Advertising copy
    draw.text(
        (width // 2, 220),
        "โปรโมชั่นพิเศษ รับส่วนลด 20% เมื่อสั่งซื้อผ่าน Mobile App วันนี้",
        fill="#f8fafc",
        font=f_hero,
        anchor="mt",
    )

    # Secondary text
    draw.text(
        (width // 2, 340),
        "บริษัท นครหลวง เมดิคอล เซ็นเตอร์ จำกัด",
        fill="#38bdf8",
        font=f_sub,
        anchor="mt",
    )

    draw.line([(150, 440), (width - 150, 440)], fill="#334155", width=2)
    draw.text((width // 2, 500), "ดาวน์โหลดได้แล้ววันนี้ทั้งระบบ iOS และ Android", fill="#94a3b8", font=f_sub, anchor="mt")

    out_path = os.path.join(OUTPUT_DIR, "sample4_signage_loopless.jpg")
    img.save(out_path, quality=95)
    print("Saved:", out_path)


# ------------------------------------------------------------------------------
# 5. Sample 5: Financial Balance Sheet Table
# ------------------------------------------------------------------------------
def create_sample5_table():
    width, height = 1100, 950
    img = Image.new("RGB", (width, height), color="#ffffff")
    draw = ImageDraw.Draw(img)

    f_title = ImageFont.truetype(FONT_TAHOMA_BOLD, 28)
    f_bold = ImageFont.truetype(FONT_TAHOMA_BOLD, 22)
    f_cell = ImageFont.truetype(FONT_TAHOMA, 21)

    # Title
    draw.text((width // 2, 50), "งบแสดงฐานะการเงิน (Financial Balance Sheet Statement)", fill="#0f172a", font=f_title, anchor="mt")
    draw.text((width // 2, 90), "ณ วันที่ 31 ธันวาคม 2568 (หน่วย: ล้านบาท)", fill="#64748b", font=f_cell, anchor="mt")

    # Table layout coordinates
    x1, x_split, x2 = 80, 720, width - 80
    y_start = 150
    row_h = 60

    # Header row
    draw.rectangle([(x1, y_start), (x2, y_start + row_h)], fill="#e2e8f0", outline="#94a3b8", width=2)
    draw.line([(x_split, y_start), (x_split, y_start + row_h)], fill="#94a3b8", width=2)
    draw.text((x1 + 20, y_start + 18), "สินทรัพย์หมุนเวียน", fill="#0f172a", font=f_bold)
    draw.text((x2 - 20, y_start + 18), "จำนวนเงิน (ล้านบาท)", fill="#0f172a", font=f_bold, anchor="ra")

    # Table rows
    rows = [
        ("เงินสดและรายการเทียบเท่าเงินสด", "328.65"),
        ("เงินลงทุนระยะสั้น - สุทธิ", "5,772.64"),
        ("ลูกหนี้การค้าและลูกหนี้หมุนเวียนอื่น - สุทธิ", "141.90"),
        ("รวมสินทรัพย์หมุนเวียน", "6,664.60"),
    ]

    for i, (item, amount) in enumerate(rows):
        y = y_start + (i + 1) * row_h
        bg_col = "#f8fafc" if i % 2 == 1 else "#ffffff"
        draw.rectangle([(x1, y), (x2, y + row_h)], fill=bg_col, outline="#cbd5e1", width=1)
        draw.line([(x_split, y), (x_split, y + row_h)], fill="#cbd5e1", width=1)

        font_to_use = f_bold if "รวม" in item else f_cell
        draw.text((x1 + 30, y + 18), item, fill="#0f172a", font=font_to_use)
        draw.text((x2 - 30, y + 18), amount, fill="#0f172a", font=font_to_use, anchor="ra")

    out_path = os.path.join(OUTPUT_DIR, "sample6_financial_table.jpg")
    img.save(out_path, quality=95)
    print("Saved:", out_path)


if __name__ == "__main__":
    create_sample1_receipt()
    create_sample2_invoice()
    create_sample3_gov_memo()
    create_sample4_signage()
    create_sample5_table()
    print("All 5 document demo assets rendered successfully!")
