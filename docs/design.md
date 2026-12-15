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

*ภาพที่ 1 · Execution Architecture (fork/join 2 โหมด) — 8 stage: INPUT → VALIDATE → Track A (TRANSFER → PLOT) / Track B (SELF-BIAS → REGION GATE) → REPORT → PROOF · PNG สำหรับรายงาน: [architecture.png](architecture.png)*

**อ่านภาพ:** Diagram นี้เป็น **vertical fork/join** ไม่ใช่ pipeline แนวนอนแบบภาพตัวอย่างในใบงาน
เพราะการตัดสินใจหลักของโปรเจกต์คือ *1 อินพุต → 1 ประตูตรวจ → 2 เส้นทางตามโหมด → รวมผลที่รายงาน → พิสูจน์ด้วย J1–J6*

- **Stage 2 · VALIDATE เป็น shared gate** ของทั้งสองโหมด; ผิดกฎ → `ERROR_INVALID_INPUT` + exit 2 โดยไม่คำนวณต่อ
  (ช่วงค่าที่รับและหน่วย mA/kΩ/V เขียนไว้ใน gate นี้)
- **Track A (curve mode):** `transfer_curve` / `transfer_current` → `plot_transfer_curve` → `outputs/transfer_curve.png`
- **Track B (bias mode):** `solve_self_bias` (bisection บน `[VP, 0]`, `f(VP)<0, f(0)>0, f′>0` → รากเดียว)
  → `check_region` → chip `OK_SATURATION` หรือ `WARNING_MODEL_LIMIT` (เคส J5: VDD = 6 V)
- **Stage 7 · REPORT** คือจุดรวม (join) ของทั้งสอง track เป็นตารางที่มีหน่วยทุกค่า
- **Stage 8 · PROOF** นำเข้าเฉพาะ core modules จึงรัน `verify_cases.py` ตรวจ J1–J6 แบบ headless ได้

**สิ่งที่ตั้งใจให้ต่างจากภาพที่ 3 ในใบงาน:** (1) แนวตั้ง + หมายเลข stage 1–8
(2) แยก Track A/B ตามการตัดสินใจ 2 โหมด (3) Region Gate มี status chip สองสถานะชัดเจน
(4) เขียน contract/units ไว้ใน validate gate (5) มี PROOF เป็น stage บังคับ ไม่ใช่กล่อง "Student Verify" ลอย ๆ

```mermaid
flowchart TB
  S1["1 INPUT · curve | bias"] --> S2["2 VALIDATE · shared gate"]
  S2 -->|invalid| E["ERROR_INVALID_INPUT → exit 2"]
  S2 -->|valid| A3["3 TRANSFER · track A"]
  S2 -->|valid| B4["4 SELF-BIAS · track B"]
  A3 --> A5["5 PLOT → PNG"]
  B4 --> B6["6 REGION GATE"]
  A5 --> S7["7 REPORT · table + units"]
  B6 --> S7
  S7 --> S8["8 PROOF · J1–J6 → validation.md"]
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
| `web.py` | `/api/curve`, `/api/bias` | JSON → JSON (rows, region, warnings, image) |

### Web layer (เพิ่มหลัง Step 6 — ไม่เปลี่ยน core)

```
CLI (argv) ─┐
            ├─→ jfet_model.py + self_bias.py  ← core เดียวกัน ไม่มีสมการซ้ำ
Web (JSON) ─┘
```

`src/web.py` เป็น thin layer ใช้ stdlib `http.server` (ไม่ต้องลง Flask) แล้วส่งผลกลับเป็น JSON
ให้ `web/index.html` แสดงตาราง/status badge/กราฟ — ทุกตัวเลขและข้อความ warning มาจาก core
ตัวเดียวกับ CLI และ `verify_cases.py` จึงไม่มีโอกาสที่ Web จะคำนวณต่างจากเคสทดสอบ
ทดสอบหน้าเว็บด้วย `python scripts/smoke_web.py` (8 requests ผ่าน) และตรวจ DOM จริงใน browser
ทั้งสามทาง: J4 → `OK_SATURATION`, J5 → `WARNING_MODEL_LIMIT`, `VGS=+1` → `ERROR`

## 8. Design Decisions

- **ทำไม bisection ไม่ใช้สูตรกำลังสอง:** `f(VGS) = IDSS(1−VGS/VP)² + VGS/RS` บน `[VP,0]` มี
  `f'(VGS) = −2·IDSS(1−VGS/VP)/VP + 1/RS > 0` ทุกจุด, `f(0)=IDSS>0`, `f(VP)=VP/RS<0`
  → รากเดียวและอยู่ในช่วงทางฟิสิกส์เสมอ ส่วนสูตรกำลังสองให้ 2 รากที่ต้องกรองเอง
- **ทำไม CLI มาก่อน Web:** กันเวลาให้ Verification (180 นาที) และทำให้รัน 6 เคสอัตโนมัติได้ก่อน
  ภายหลังเพิ่ม Web เป็นชั้นนำเสนอแยกต่างหาก โดยห้ามเขียนสมการซ้ำ — Web เรียก core ตัวเดิม
  (IMG/region/warning เหมือนกันทุกประการ) จึงไม่กระทบ `verify_cases.py`
- **ทำไมหน่วยเดียว mA/kΩ/V:** ลดจุดผิดพลาดเรื่องหน่วย ตรงกับเคสทดสอบทั้งหมด
- **เครื่องมือวาด Diagram:** Skill `diagram-design` ไม่ได้ติดตั้งใน session นี้ จึงใช้ Mermaid
  (source แก้ได้ใน markdown) + `docs/architecture.svg`/`architecture.png` (ภาพเปิดดูได้ทันที)
  ตามที่ใบงานอนุญาต
- **ทำไมรูปแบบ Diagram ต่างจากภาพที่ 3 ในใบงาน:** ใช้แนวตั้ง + หมายเลข stage 1–8 และแยก
  Track A/B ตามการตัดสินใจเรื่อง 2 โหมดของฉันเอง (ภาพในใบงานเป็น pipeline แนวนอน 5 กล่องเดียว)
  ทำให้เห็นทันทีว่า `vgs` อยู่ใน Track A เท่านั้น และ Track B ต้องผ่าน Region Gate ก่อนรายงานผล
- **ทำไมแยกสถานะ OK/WARNING ในภาพ:** เคส J5 (VDD ต่ำ) ต้องจบที่ `WARNING_MODEL_LIMIT`
  ไม่ใช่ `OK_SATURATION`; chip สองสถานะทำให้เห็นว่า "ผลลัพธ์ยังออก แต่ความน่าเชื่อถือลดลง"
- **ทำไม PROOF เป็น stage แยก:** `verify_cases.py` นำเข้าเฉพาะ core modules (`jfet_model`, `self_bias`)
  จึงรัน J1–J6 ได้ headless ไม่ต้องมี matplotlib หรือ CLI — หลักฐานใน `docs/validation.md`
  จึงไม่ขึ้นกับ UI

## 9. Approval

Design reviewed and approved by me — เลือกแยกโมดูลคำนวณ (`jfet_model.py`, `self_bias.py`)
ออกจาก CLI เพื่อให้รัน `scripts/verify_cases.py` ตรวจ 6 เคสได้โดยไม่ต้องพึ่ง Web/กราฟ และ
ทำให้จุดที่ฉันเคยพลาด (VDS check) ถูกตรวจทุกครั้งที่มีการคำนวณ Q-point
