# JFET-analyzer — Design Document

## 1. Problem Statement

ฉันเป็นนักศึกษาแลป Electronics ที่ต้องส่งการบ้าน JFET self-bias บ่อยครั้ง และต้องตรวจคำตอบ
ด้วยมือก่อนส่ง การคำนวณมือใช้เวลา 5–10 นาทีต่อข้อ และจุดที่พลาดบ่อยที่สุดคือการลืมตรวจ
`VDS ≥ VGS − VP` แล้วเข้าใจผิดว่าวงจรอยู่ใน saturation ซึ่งเป็นวิธีคิดที่ติดไปถึงข้อสอบ
โปรแกรมนี้จึงรับ `IDSS, VP, VDD, RD, RS` แล้วรายงาน `IDQ, VGSQ, VDSQ` พร้อมหน่วย
และบอก region/warning ทุกครั้ง เพื่อให้ตรวจการบ้านได้ในไม่กี่วินาที

## 2. Scope & Modes

| โหมด | CLI | รับ | คืน |
|---|---|---|---|
| curve | `curve` | `idss, vp, [vgs]` | ชุดจุด `(VGS, ID)` + PNG + ค่า ID ที่ VGS ที่ขอ |
| bias | `bias` | `idss, vp, vdd, rd, rs` | `idq, vgsq, vdsq, vd, vs, region, warnings` |

**กฎ:** `vgs` ไม่ใช่ input ของโหมด bias (คำนวณจาก `VGS = −ID·RS`); ถ้าส่งมาในโหมด bias → error

## 3. Functional Requirements

| ID | Requirement | Input → Output |
|---|---|---|
| FR-01 | คำนวณ ID ตาม Shockley ใน `VP ≤ VGS ≤ 0` | `(vgs, idss, vp)` → `id` (mA) |
| FR-02 | `VGS ≤ VP` → ID = 0 และ region = `CUTOFF` | `(vgs ≤ vp)` → `0.0, CUTOFF` |
| FR-03 | สร้างชุดข้อมูล ≥ 200 จุดจาก VP ถึง 0 และบันทึกกราฟพร้อม Q-point | `(idss, vp)` → `outputs/transfer_curve.png` |
| FR-04 | หา Q-point self-bias ด้วย bisection บน `[VP, 0]` | `(vdd, rd, rs, idss, vp)` → `idq, vgsq, vdsq, vd, vs` |
| FR-05 | ตรวจ `VDS ≥ VGS − VP` และรายงาน region + warning | `(vds, vgs, vp)` → `SATURATION` / `MODEL_NOT_APPLICABLE` |
| FR-06 | ปฏิเสธ input นอกขอบเขตพร้อมบอกค่าและเหตุผล (ไม่ crash) | `idss ≤ 0, vp ≥ 0, rs ≤ 0, vgs > 0` → error message + exit code ≠ 0 |
| FR-07 | แสดงผลเป็นตารางมีหน่วยทุกค่า | ผลคำนวณ → ตาราง text/markdown |

## 4. Non-functional Requirements

- **NFR-01** ทุกค่าที่แสดงมีหน่วยกำกับ และใช้ระบบหน่วยเดียว **mA, kΩ, V**
- **NFR-02** ผลลัพธ์ deterministic — tolerance ของ bisection ประกาศชัด (`1e-9`) และ iteration ≤ 200
- **NFR-03** dependency ≤ `matplotlib` + Python standard library; รันได้ด้วยคำสั่งเดียวจาก README

## 5. Input / Output Contract

| ค่า | หน่วย | ช่วงที่ยอมรับ | ถ้าไม่ผ่าน |
|---|---|---|---|
| `idss` | mA | `0 < idss ≤ 100` | error |
| `vp` | V | `−50 ≤ vp < 0` | error (N-channel เท่านั้น) |
| `vdd` | V | `0 < vdd ≤ 100` | error |
| `rd` | kΩ | `0 ≤ rd ≤ 1000` | error |
| `rs` | kΩ | `0 < rs ≤ 1000` | error |
| `vgs` | V | `≤ 0` (โหมด curve) | `> 0` → error, `≤ vp` → CUTOFF |

Output: `idq (mA)`, `vgsq/vdsq/vd/vs (V)`,
`region ∈ {OK_SATURATION, WARNING_CUTOFF, WARNING_MODEL_LIMIT}`, `warnings: list[str]`

## 6. Acceptance Criteria

| ID | Input | Expected Behavior |
|---|---|---|
| AC-01 | `idss=8, vp=−4, vgs=0` | `id = 8 mA` |
| AC-02 | `vgs = vp = −4` | `id = 0`, region `CUTOFF` |
| AC-03 | `vgs = −2` | `id = 2 mA` (8 × 0.5²) |
| AC-04 | `vdd=15, rd=2, rs=1, idss=8, vp=−4` | `idq=2 mA, vgsq=−2 V, vdsq=9 V`, `OK_SATURATION` |
| AC-05 | เปลี่ยนเฉพาะ `vdd=6` | `vdsq=0 V < VGS−VP=2 V` → `WARNING_MODEL_LIMIT` + warning (ไม่ใช่ OK) |
| AC-06 | `vp=+3` หรือ `vgs=+1` | error message ระบุค่าและเหตุผล, exit code ≠ 0 |

## 7. Architecture

![Architecture Diagram](architecture.svg)

*ภาพที่ 1 · Data Flow ของ JFET-analyzer — CLI → Validate → แยก Transfer / Self-Bias → Plot / Region Check → Result + Status → ตรวจ J1–J6 · PNG สำหรับรายงาน: [architecture.png](architecture.png)*

**อ่านภาพ:** พื้นที่เส้นประสีเขียวคือ **CORE** (`jfet_model.py`, `self_bias.py`) ที่ import ได้โดยไม่ต้องมี
matplotlib จึงรัน `scripts/verify_cases.py` แบบ headless ได้ · **เส้นทึบ** = เส้นทางปกติ ·
**เส้นประสีน้ำตาล** = เส้นทาง Warning เมื่อ `VDS < VGS − VP` (เคส J5: VDD = 6 V) ·
ใน Self-Bias Solver ระบุเงื่อนไข bisection `f(VP) < 0, f(0) > 0, f′ > 0` ซึ่งรับประกันรากเดียว
ในช่วง `[VP, 0]` (ไม่ต้องเลือกรากจากสูตรกำลังสอง)

**เส้นทางข้อมูล:** CLI ส่ง arguments → `validate_parameters` ตรวจหน่วย/ช่วง/เครื่องหมาย ถ้าไม่ผ่าน
→ error พร้อมค่าและเหตุผล (exit 2) ถ้าผ่าน → แยก 2 ทาง: (1) `transfer_curve` → `plot_transfer_curve`
→ ไฟล์ PNG มีแกน/หน่วยและจุด Q; (2) `solve_self_bias` หารากด้วย bisection → `check_region`
ตรวจ `VDS ≥ VGS − VP` → นำผลทั้งสองทางมารวมเป็นตารางมีหน่วย + region/warnings →
`scripts/verify_cases.py` ตรวจ J1–J6 → นักศึกษาบันทึก Observed ลง `docs/validation.md`

```mermaid
flowchart LR
  A[CLI args: curve / bias] --> B[validate_parameters]
  B -->|invalid| E[ERROR_INVALID_INPUT + exit 2]
  B -->|valid| C[transfer_curve / transfer_current]
  B -->|valid| D[solve_self_bias — bisection VP..0]
  C --> F[plot_transfer_curve → PNG + Q]
  D --> G[check_region: VDS ≥ VGS − VP ?]
  F --> H[Result table + units]
  G -->|OK_SATURATION| H
  G -.->|WARNING_MODEL_LIMIT (J5)| H
  H --> I[verify_cases.py J1–J6 → validation.md]
```

| Module | Function | Input → Output |
|---|---|---|
| `jfet_model.py` | `validate_parameters` | ค่าดิบ → `None` หรือ `ValueError` |
| | `transfer_current` | `(vgs, idss, vp)` → `float` mA |
| | `transfer_curve` | `(idss, vp, n)` → `list[(vgs, id)]` |
| | `plot_transfer_curve` | `(curve, qpoint, path)` → PNG |
| `self_bias.py` | `solve_self_bias` | `(vdd, rd, rs, idss, vp)` → `dict` |
| | `check_region` | `(vds, vgs, vp, idq)` → `(region, warnings)` |
| `cli.py` | `main` | `argv` → stdout/ตาราง + exit code |

## 8. Design Decisions

- **ทำไม bisection ไม่ใช้สูตรกำลังสอง:** `f(VGS) = IDSS(1−VGS/VP)² + VGS/RS` บน `[VP,0]` มี
  `f'(VGS) = −2·IDSS(1−VGS/VP)/VP + 1/RS > 0` ทุกจุด, `f(0)=IDSS>0`, `f(VP)=VP/RS<0`
  → รากเดียวและอยู่ในช่วงทางฟิสิกส์เสมอ ส่วนสูตรกำลังสองให้ 2 รากที่ต้องกรองเอง
- **ทำไมเลือก CLI ไม่ทำ Web:** กันเวลาให้ Verification (180 นาที) และทำให้รัน 6 เคสอัตโนมัติได้
- **ทำไมหน่วยเดียว mA/kΩ/V:** ลดจุดผิดพลาดเรื่องหน่วย ตรงกับเคสทดสอบทั้งหมด
- **เครื่องมือวาด Diagram:** Skill `diagram-design` ไม่ได้ติดตั้งใน session นี้ จึงใช้ Mermaid
  (source แก้ได้ใน markdown) + `docs/architecture.svg`/`architecture.png` (ภาพเปิดดูได้ทันที)
  ตามที่ใบงานอนุญาต
- **ทำไม Diagram แยก Core band ออกจาก CLI:** เพื่อชี้ว่า `verify_cases.py` ตรวจ J1–J6 ได้โดยไม่ต้อง
  import matplotlib หรือสร้างกราฟ (headless) ส่วน CLI เป็นเพียง thin layer ที่ parse args และพิมพ์ตาราง
  — ทำให้การตรวจสอบไม่ขึ้นกับ UI และตรงกับหลักฐานใน `docs/validation.md`
- **ทำไมแยกเส้นทาง Warning ออกจากเส้นทางปกติ:** เคส J5 (VDD ต่ำ) ต้องจบที่ `WARNING_MODEL_LIMIT`
  ไม่ใช่ `OK_SATURATION`; Diagram จึงมีเส้นประแยกให้เห็นว่า "ผลลัพธ์ยังออก แต่คุณภาพลดลง"

## 9. Approval

Design reviewed and approved by me — เลือกแยกโมดูลคำนวณ (`jfet_model.py`, `self_bias.py`)
ออกจาก CLI เพื่อให้รัน `scripts/verify_cases.py` ตรวจ 6 เคสได้โดยไม่ต้องพึ่ง Web/กราฟ และ
ทำให้จุดที่ฉันเคยพลาด (VDS check) ถูกตรวจทุกครั้งที่มีการคำนวณ Q-point
