# VeriTask — Simple Explanation

---

### 1. Yeh Project Hai Kya? (Ek Line Me)
Socho aapko kisi **AI ya software developer ka test (exam)** lena hai.
Aam taur par aapko khud baith kar:
1. Question likhna padta hai,
2. Uska sahi answer (solution) likhna padta hai,
3. Aur check karne ke liye test cases likhne padte hain.

**VeriTask ek "Automatic Coding Exam Maker + Quality Checker" hai.**
Aap isko ek sample app (jaise hamara mini shopping app **ShopLite**) dete ho, aur yeh **khud-ba-khud naye coding questions, unke sahi answers, aur unko check karne wale tests bana deta hai** — aur proof bhi deta hai ki saare questions sahi aur alag-alag hain.

---

### 2. Yeh Kyun Banaya Gaya Hai?
- **Haath se questions banana bahut slow hai.**
- **Purane questions AI yaad kar leta hai (cheating/leakage)**, isliye naye questions chahiye hote hain.
- **Kabhi-kabhi question ya test galat ban jaata hai** — jaise question itna aasaan ho ki bina kuch kiye pass ho jaye, ya uska answer hi galat ho.

VeriTask yeh teenon problems solve karta hai: **har baar naye, alag-alag, aur 100% tested questions bana kar.**

---

### 3. Yeh Kaam Kaise Karta Hai? (5 Simple Steps)

Isko ek **School Exam System** ki tarah samjho:

#### Step 1: Pehle App Ko Padhta Hai (`Analyze`)
Jaise teacher pehle syllabus dekhta hai, VeriTask sample shopping app (`ShopLite`) ko padhta hai aur samajhta hai ki usme kya-kya hai (jaise Cart, Inventory, Orders, Pricing).

#### Step 2: Naye Questions Banata Hai (`Generate`)
Iske paas **10 question-formats (templates)** hain — kuch naye features add karne ke (jaise *"discount code lagao"*, *"wishlist banao"*, *"tax jodo"*), kuch bugs fix karne ke (jaise *"cart me item galat remove ho raha hai"*), aur kuch code saaf karne ke.

Har question ke andar yeh chhote-chhote rules badalta rehta hai (jaise kabhi 10% discount, kabhi ₹500 fixed discount, kabhi expiry date ke saath, kabhi bina expiry ke).
Iska fayda: **ek hi topic se kai alag-alag questions ban jaate hain!**

Har question ke 2 hisse alag rakhe jaate hain:
- **Student / AI ko jo milta hai:** Question sheet (`TASK.md`), purana code, aur 2-3 example tests.
- **Teacher ke paas jo secret rehta hai:** Sahi answer (`reference.patch`) aur poore checking tests (`hidden_tests`).

#### Step 3: Khud Check Karta Hai Ki Question Sahi Hai Ya Nahi (`Validate`)
Question student ko dene se pehle VeriTask khud 8 checks lagata hai:
- **Kya bina code likhe pass ho raha hai?** Agar haan, toh question bekaar hai -> **Reject**.
- **Kya hamara sahi answer lagane par saare tests pass ho rahe hain?** Agar nahi -> **Reject**.
- **Kya har baar same result aata hai (5 baar check)?** Agar kabhi pass aur kabhi fail ho -> **Reject**.
- **Kya tests sach me strong hain?** Yeh jaan-boojh kar answer me chhoti galti karke dekhta hai — agar tests us galti ko pakad lete hain, tabhi question **Accept** hota hai!
- **Kya question sheet me answer leak toh nahi hua?** Check karke confirm karta hai ki koi cheating hint nahi hai.

#### Step 4: Test Karke Proof Deta Hai (`Evaluate` + `Repeatability`)
- **Zero-effort test (`noop`):** Bina kuch code badle run karne par **0%** marks aate hain (matlab question nakli nahi hai).
- **Sahi answer test (`reference`):** Sahi solution lagane par **100%** marks aate hain (matlab question solve ho sakta hai).
- **Same number (`seed=42`) dubara dene par** exact wahi questions bante hain (100% repeatable), aur **alag number (`seed=43`) dene par** naye questions bante hain.

#### Step 5: Report aur Dashboard Dikhata Hai
End me yeh saare numbers, charts, aur ek sundar website jaisa **Dashboard** (`http://localhost:8501`) bana deta hai jahan judge ya user click karke saare questions, answers, aur graphs dekh sakta hai.

---

### 4. Aap Ise Kaise Chala Sakte Ho?

1. **Dashboard dekhne ke liye** (already chal raha hai):
   Browser me kholo: **http://localhost:8501**
2. **Naye 12 questions banana aur poori report nikalne ke liye:**
   ```bash
   python -m veritask run-all --count 12 --seed 42
   ```
3. **Koi ek question padhne ke liye:**
   ```bash
   python -m veritask show b368d96c3efc
   ```
