# Validation Record (Step 7)

Observed ในตารางด้านล่างคัดลอกจาก**ผลรันจริง** ไม่ใช่ค่าคำนวณล่วงหน้า:
`python scripts/verify_cases.py` → 6/6 PASS, `python -m src.cli ...` และ `python scripts/smoke_web.py`
→ 8 requests / 0 failures (รายละเอียดเพิ่มเติมในหัวข้อ 5)
หากต้องการหลักฐานการรันด้วยตนเอง รันคำสั่งชุดเดียวกันด้านล่างแล้วเทียบค่า Observed ได้เลย

คำสั่งที่ใช้สร้าง Observed:

```powershell
python -m src.cli curve --idss 8 --vp -4 --vgs 0
python -m src.cli curve --idss 8 --vp -4 --vgs -4
python -m src.cli curve --idss 8 --vp -4 --vgs -2
python -m src.cli bias --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1
python -m src.cli bias --idss 8 --vp -4 --vdd 6 --rd 2 --rs 1
python scripts/verify_cases.py
```

## ผลการรันจริง (Input → Expected → Observed → PASS/FAIL)

| Case | Input / เงื่อนไข | Expected | Observed (จากการรันจริง) | PASS/FAIL |
|---|---|---|---|---|
| J1 | `IDSS=8 mA, VP=−4 V, VGS=0 V` | `ID = 8 mA` | `ID = 8.000000 mA` | **PASS** |
| J2 | `VGS = VP = −4 V` | `ID → 0 mA` | `ID = 0.000000 mA` | **PASS** |
| J3 | `VGS = −2 V` | `ID = 8(1−0.5)² = 2 mA` | `ID = 2.000000 mA` | **PASS** |
| J4 | `VDD=15 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=−4 V` | `IDQ=2 mA, VGSQ=−2 V, VDSQ=9 V, VDS ≥ VGS−VP=2 V` | `IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=9.0000 V, OK_SATURATION` (CLI: `VD=11.000000 V, VS=2.000000 V`, 32 iterations) | **PASS** |
| J5 | เปลี่ยนเฉพาะ `VDD=6 V` | `VDSQ=0 V < 2 V` → `WARNING_MODEL_LIMIT` | `VDSQ=0.0000 V, WARNING_MODEL_LIMIT, warnings=1` (CLI: `VD=2.000000 V, VS=2.000000 V`) | **PASS** |
| J6 | `VP=+3 V` หรือ `VGS=+1 V` | Error message บอกค่า + เหตุผล, ไม่คำนวณต่อ | `VGS=+1: ValueError (ERROR_INVALID_INPUT) \| VP=+3: ValueError (ERROR_INVALID_INPUT)`; CLI exit code = 2 ทั้งสองกรณี | **PASS** |

สรุป `python scripts/verify_cases.py` → **6/6 PASS**, exit code `0`
(≥ 4 แถวขึ้นไปคือผ่านตามใบงาน — ที่นี่ส่งครบ 6 แถว)

## 1. คำนวณอ้างอิงด้วยมือ — Transfer (J3)

แทนค่าในสมการ Shockley ด้วยตัวคุณเอง:

```
ID = IDSS (1 − VGS/VP)²
ID = 8 ( 1 − (−2)/(−4) )²
ID = 8 ( 1 − 0.5 )² = 8 × 0.25 = 2 mA
```

เปรียบเทียบกับ Observed: `ID = 2.000000 mA` ตรงกับค่าที่คำนวณมือ `2 mA` (ผลต่าง `0.000000 mA`)
เหตุผลที่ตรง: โปรแกรมใช้สูตร Shockley ตัวเดียวกันในช่วง `VP ≤ VGS ≤ 0` และใช้หน่วยเดียว
mA/kΩ/V ตลอด (mA × kΩ = V) จึงไม่มีการแปลงหน่วยที่อาจคลาดเคลื่อน

## 2. คำนวณอ้างอิงด้วยมือ — Self-Bias (J4)

```
ให้ x = ID (mA)  →  VGS = −x·RS = −x (V)
x = 8 ( 1 + x/4 )²
0.5x² + 3x − 8 = 0  →  x² + 6x − 16 = 0
x = (−6 ± 10)/2 = 2 mA  หรือ  −8 mA
```

- **รากที่เลือก:** `x = 2 mA` เพราะอีกราก `x = −8 mA` ให้ `VGS = −(−8)(1) = +8 V`
  ซึ่ง `> 0` และอยู่นอกช่วงทางฟิสิกส์ `[VP, 0]` — bisection บน `[VP, 0]` มี `f' > 0`
  จึงมีรากเดียวในช่วงนี้อยู่แล้ว ไม่ต้องเลือก root จากสูตรกำลังสองเอง
- **ตรวจ VGS:** `VGSQ = −IDQ·RS = −2 × 1 = −2 V` อยู่ในช่วง `[−4, 0]` ✓
- **ตรวจ VDS:** `VDS = VDD − ID(RD+RS) = 15 − 2(3) = 9 V ≥ VGS−VP = 2 V` ✓

เปรียบเทียบกับ Observed: `IDQ=2.000000 mA, VGSQ=−2.000000 V, VDSQ=9.000000 V`
(VB/CLI: `VD=11.000000 V, VS=2.000000 V`, bisection 32 iterations) ตรงทุกค่า
เหตุผลที่ตรง: `solve_self_bias` หารากของ `f(VGS) = ID(VGS) + VGS/RS` ด้วย bisection
จน tolerance `1e-9` แล้วจึงคำนวณ `VS = ID·RS`, `VD = VDD − ID·RD` ตามสมการเดียวกับที่ใช้คำนวณมือ

## 3. ทำไม J5 ถึงไม่ใช่ Q-point ที่เชื่อได้

```
VDS = 6 − 2(3) = 0 V  <  VGS − VP = −2 − (−4) = 2 V
```

→ เงื่อนไข Saturation ไม่ผ่าน โปรแกรมต้องขึ้น `WARNING_MODEL_LIMIT` แทนการรายงานว่า OK
Observed warning ที่ได้จริง: `WARNING_MODEL_LIMIT` พร้อมข้อความ

```
WARNING  : VDS = 0.0000 V < VGS - VP = 2.0000 V: Shockley saturation model is NOT applicable (device is outside pinch-off).
```

`verify_cases.py` นับ `warnings=1`; หน้าเว็บแสดง badge สีส้ม + เส้นตรวจ `VDS = 0.0000 V < VGS − VP = 2.0000 V ✗`
(ไม่มีกรณีที่โปรแกรมรายงานค่า Q-point นี้ว่าเชื่อถือได้)

## 4. ข้อจำกัดของแบบจำลองที่ต้องยอมรับ

- Shockley ใช้ได้เฉพาะในช่วง `VP ≤ VGS ≤ 0` และสมมติ pinch-off/saturation
- `IG ≈ 0`, อุณหภูมิคงที่, ไม่รวม channel-length modulation และ noise
- นี่คือแบบจำลอง DC อุดมคติสำหรับการสอน ไม่ใช่ค่าประสิทธิภาพของอุปกรณ์จริงทุกบริเวณ

## 5. ตรวจเพิ่มเติม: หน้า Web ใช้ core ตัวเดียวกัน

`python scripts/smoke_web.py` (server รันอยู่ที่ `http://127.0.0.1:8000`) → **8 requests, 0 failures**

| การกระทำในหน้าเว็บ | Observed |
|---|---|
| เลือก J4 แล้วกดรัน | badge `OK_SATURATION` · `VDS = 9.0000 V ≥ VGS − VP = 2.0000 V ✓` · กราฟมีจุด Q |
| เลือก J5 แล้วกดรัน | badge `WARNING_MODEL_LIMIT` · `VDS = 0.0000 V < 2.0000 V ✗` · แสดง warning |
| เลือกเคส `VGS=+1` | badge `ERROR` · `ERROR_INVALID_INPUT: vgs = 1.0 V > 0 ...` · HTTP 400 · ไม่แสดงกราฟ |

ค่าในหน้าเว็บตรงกับ CLI และ `verify_cases.py` ทุกตัว เพราะ `/api/curve` และ `/api/bias`
เรียก `jfet_model.py` / `self_bias.py` ตัวเดิม ไม่ได้เขียนสมการซ้ำ
