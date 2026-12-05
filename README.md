# Trading Copilot

ผู้ช่วย AI สำหรับเรียนรู้หุ้นไทย (SET) และหุ้นอเมริกา (NYSE/Nasdaq) และช่วยคุมวินัยการเทรด

> **ข้อจำกัดความรับผิดชอบ:** แอปนี้เป็นเครื่องมือเพื่อการศึกษาเท่านั้น ไม่ใช่คำแนะนำการลงทุน
> AI อธิบายว่าข้อมูลบอกอะไร แต่ไม่บอกว่าควรซื้อ ขาย หรือถือ และไม่ทำนายราคา
> การลงทุนมีความเสี่ยง ผู้ใช้ต้องศึกษาและตัดสินใจด้วยตนเอง

## หลักการออกแบบ

1. **โค้ดคำนวณ AI อธิบาย** ตัวเลขทุกตัวคำนวณด้วย Python ส่วน LLM ตีความเป็นภาษาคนเท่านั้น
2. **ไม่ชี้นำการซื้อขาย** อยู่ใน system prompt ตัวตรวจในโค้ด และชุด eval
3. **ดูวันละครั้งก็พอ** ใช้ข้อมูลรายวัน (end-of-day) ไม่มีราคาเรียลไทม์
4. **ผู้ใช้คนแรกคือตัวเราเอง**

## โครงสร้าง

```text
apps/web          Frontend: React + Vite + TypeScript
apps/api          API: Node.js + Hono บน Lambda
apps/ai           AI + Data: Python บน Lambda (จัดการด้วย uv)
packages/db       Drizzle schema + migration (เจ้าของ schema ที่เดียว)
packages/shared   type และ zod schema ที่ใช้ร่วมกัน
infra             AWS CDK (TypeScript) region ap-southeast-2 (ซิดนีย์)
docs/adr          บันทึกการตัดสินใจ
```

## ความปลอดภัย: ห้ามทำ API key หลุด

- ห้ามใส่ key ในโค้ด หรือในไฟล์ที่ commit ทุกชนิด
- บน AWS เก็บ key ใน **SSM Parameter Store (SecureString)** เท่านั้น
- รันในเครื่องให้ copy `.env.example` เป็น `.env` แล้วใส่ค่าใน `.env` (ไฟล์นี้ถูก ignore แล้ว)
- GitHub Actions เชื่อม AWS ด้วย OIDC ไม่เก็บ AWS access key ใน GitHub
- ทุก commit ผ่าน **gitleaks** ตรวจหาความลับก่อน

### เปิดใช้ pre-commit hook (ทำครั้งเดียวต่อเครื่อง)

1. ติดตั้ง gitleaks: `winget install gitleaks`
2. เปิด hook: `git config core.hooksPath .githooks`

ถ้าไม่มี gitleaks hook จะไม่ยอมให้ commit

## เครื่องมือที่ต้องมี

Node.js 22+, pnpm, Python 3.12 (ผ่าน uv), Docker, AWS CLI v2, gitleaks

## การทำงานกับ git

```text
main      ← โค้ดที่ deploy ขึ้น AWS (merge จาก develop เท่านั้น)
  └─ develop   ← รวมงานที่เสร็จแล้ว รอปล่อย
       ├─ feature/*   ฟีเจอร์ใหม่
       ├─ fix/*       แก้บั๊ก
       └─ chore/*     งานตั้งค่า เครื่องมือ เอกสาร
```

1. แตก branch งานจาก `develop` เช่น `feature/watchlist-prices`
2. เสร็จแล้วเปิด pull request เข้า `develop` (CI ต้องผ่าน)
3. พร้อมปล่อยเมื่อไหร่ เปิด pull request จาก `develop` เข้า `main` แล้ว deploy อัตโนมัติ

- ห้าม push ตรงเข้า `main` และ `develop`
- commit แบบ Conventional Commits คำอธิบายภาษาไทย เช่น `feat(ai): เพิ่ม RSI ใน analyzer`
