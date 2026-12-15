# JFET-analyzer

เครื่องมือวิเคราะห์ **N-channel JFET แบบ DC** 2 โหมด: เส้น Transfer Characteristic ตามสมการ
Shockley และจุดทำงาน Self-Bias พร้อมตรวจว่าแบบจำลองยังใช้ได้อยู่หรือไม่

> หน่วยที่ใช้ทั้งระบบ: **ID = mA, VGS/VP/VDD = V, R = kΩ** (mA × kΩ = V — ไม่ต้องแปลง)

## ติดตั้ง

```powershell
python --version
python -m pip install -r requirements.txt
```

## รัน

```powershell
# โหมด curve — กราฟ ID (mA) vs VGS (V) และติ๊กจุดที่ VGS ที่ระบุ
python -m src.cli curve --idss 8 --vp -4
python -m src.cli curve --idss 8 --vp -4 --vgs -2

# โหมด bias — หา Q-point จาก VDD, RD, RS (VGS ถูกคำนวณจาก VGS = -ID*RS)
python -m src.cli bias --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1

# กรณี VDD ต่ำ → ต้องขึ้น WARNING_MODEL_LIMIT ไม่ใช่รายงาน OK
python -m src.cli bias --idss 8 --vp -4 --vdd 6 --rd 2 --rs 1
```

ผลลัพธ์:

- ตาราง `IDQ (mA), VGSQ (V), VDSQ (V), VD (V), VS (V)` + `region` + `warnings`
- กราฟ `outputs/transfer_curve.png` (มีชื่อแกน/หน่วยและจุด Q)

### ตัวอย่าง Input → Output (รันจริง)

**1) โหมด `curve` — จุด VGS = −2 V:**

```powershell
python -m src.cli curve --idss 8 --vp -4 --vgs -2
```

```
| quantity     |        value | unit |
|----------------|--------------|------|
| VGS          |    -2.000000 | V |
| ID           |     2.000000 | mA |
Saved plot: outputs\transfer_curve.png
```

**2) โหมด `bias` — J4, อยู่ใน saturation:**

```powershell
python -m src.cli bias --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1
```

```
| quantity     |        value | unit |
|----------------|--------------|------|
| IDQ          |     2.000000 | mA |
| VGSQ         |    -2.000000 | V |
| VDSQ         |     9.000000 | V |
| VD           |    11.000000 | V |
| VS           |     2.000000 | V |
Region   : OK_SATURATION
Bisection: 32 iterations
```

**3) โหมด `bias` — J5, เปลี่ยนเฉพาะ VDD = 6 V (แบบจำลองไม่ครอบคลุม):**

```powershell
python -m src.cli bias --idss 8 --vp -4 --vdd 6 --rd 2 --rs 1
```

```
| quantity     |        value | unit |
|----------------|--------------|------|
| IDQ          |     2.000000 | mA |
| VGSQ         |    -2.000000 | V |
| VDSQ         |     0.000000 | V |
| VD           |     2.000000 | V |
| VS           |     2.000000 | V |
Region   : WARNING_MODEL_LIMIT
Bisection: 32 iterations
WARNING  : VDS = 0.0000 V < VGS - VP = 2.0000 V: Shockley saturation model is NOT applicable (device is outside pinch-off).
```

## หน้า Web (ไม่ต้องติดตั้ง Flask)

```powershell
python -m src.web --port 8000
```

แล้วเปิด **http://127.0.0.1:8000** (กด Ctrl+C ที่หน้า terminal เพื่อหยุด)

- เลือกแท็บ `Transfer Curve` หรือ `Self-Bias` แล้วกรอกค่า IDSS/VP (และ VGS หรือ VDD/RD/RS ตามโหมด)
- ผลลัพธ์แสดงเป็นตารางมีหน่วย + **status badge** (`OK_SATURATION` / `WARNING_MODEL_LIMIT`)
- กราฟ `ID (mA) vs VGS (V)` แสดงในหน้าเว็บเลย พร้อมจุด Q
- input ผิดกฎ → ข้อความ `ERROR_INVALID_INPUT` แสดงในหน้า (HTTP 400)
- **ไม่มี dependency เพิ่ม**: HTTP ใช้ stdlib `http.server`; ตัวเลขทุกตัวมาจาก `jfet_model.py` / `self_bias.py` ตัวเดียวกับ CLI

ทดสอบ API แบบไม่เปิด browser:

```powershell
python scripts/smoke_web.py      # ต้องเปิด server ค้างไว้ก่อน → 8 requests, 0 failures
```

## ตรวจ 6 เคส (J1–J6)

```powershell
python scripts/verify_cases.py
```

สคริปต์พิมพ์ `Expected | Observed | PASS/FAIL` และ exit code `0` ถ้าทุกเคสผ่าน
ผลรันจริง → **6/6 PASS** โดยค่า `Observed` ถูกบันทึกไว้แล้วใน `docs/validation.md`

## โครงไฟล์

```
jfet-analyzer/
├── README.md · requirements.txt · .gitignore
├── src/
│   ├── jfet_model.py     # validate_parameters, transfer_current, transfer_curve, plot
│   ├── self_bias.py      # solve_self_bias, check_region
│   ├── cli.py            # argparse: curve | bias
│   ├── web.py            # stdlib HTTP server + /api/curve, /api/bias
│   └── __init__.py
├── web/index.html        # หน้าเว็บ (HTML/CSS/JS ไฟล์เดียว)
├── scripts/
│   ├── verify_cases.py   # J1–J6 headless
│   └── smoke_web.py      # ทดสอบ web API
├── docs/{ideas,design,validation,architecture}.md/.svg/.png
└── outputs/transfer_curve.png
```

## สมการที่ใช้

```
ID = IDSS (1 − VGS/VP)²        สำหรับ VP ≤ VGS ≤ 0,  VP < 0
VGS = −ID·RS                    (IG ≈ 0, gate ต่อกราวด์ผ่าน RG)
VD = VDD − ID·RD
VDS = VDD − ID(RD + RS)
เงื่อนไข saturation:  VDS ≥ VGS − VP
```

Bisection บนช่วง `[VP, 0]` ใช้เพราะ `f(VGS) = ID(VGS) + VGS/RS` เป็นฟังก์ชันเพิ่มแบบ
strict และเปลี่ยนเครื่องหมายระหว่างสองจุด → มีรากเดียวในช่วงทางฟิสิกส์เสมอ
(ไม่เลือก root จากสมการกำลังสองโดยไม่ตรวจช่วง)

## ข้อจำกัดของโมเดล

- ใช้ได้เฉพาะ DC, N-channel, Shockley ideal model, `VP ≤ VGS ≤ 0`
- `VGS > 0` → error; `VGS ≤ VP` → cutoff (`ID = 0`)
- ไม่รองรับ AC/small-signal, MOSFET, P-channel, SPICE หรือวงจรหลายทรานซิสเตอร์
- ไม่รวม channel-length modulation, temperature effect และ noise
