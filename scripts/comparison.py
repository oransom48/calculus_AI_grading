import pandas as pd
import json

# 1. โหลดข้อมูลคะแนนที่คนตรวจ (Ground Truth)
# สมมติว่าสร้างไฟล์ human_scores.csv ไว้แล้ว
df_human = pd.read_csv('human_scores.csv')
df_human['student_id'] = df_human['student_id'].astype(str) # แปลงรหัสเป็น String ให้ตรงกับ JSON

# 2. โหลดข้อมูล JSON ที่ได้จาก AI (จากขั้นตอนก่อนหน้า)
# สมมติว่าบันทึกผลลัพธ์จาก AI ไว้ในไฟล์ ai_results.json
with open('ai_results.json', 'r', encoding='utf-8') as f:
    ai_data = json.load(f)

# แปลง JSON ของ AI ให้อยู่ในรูปแบบตาราง (DataFrame)
ai_rows = []
for student in ai_data:
    row = {'student_id': str(student['student_id'])}
    # ดึงคะแนนรายข้อ
    for q in student['questions']:
        row[f"q{q['question_number']}_ai_score"] = q['score']
    row['total_ai_score'] = student['total_score']
    ai_rows.append(row)

df_ai = pd.DataFrame(ai_rows)

# 3. นำตารางมาชนกัน (Merge) ด้วยรหัสนิสิต
df_compare = pd.merge(df_human, df_ai, on='student_id', how='inner')

# 4. คำนวณความคลาดเคลื่อน (Error)
# สร้างคอลัมน์ใหม่เพื่อดูว่า AI ให้คะแนนห่างจากคนเท่าไหร่ (คน - AI)
df_compare['q1_diff'] = df_compare['q1_human_score'] - df_compare['q1_ai_score']
df_compare['q2_diff'] = df_compare['q2_human_score'] - df_compare['q2_ai_score']
df_compare['total_diff'] = df_compare['total_human_score'] - df_compare['total_ai_score']

# 5. สรุปผลและส่งออกเป็น Excel
print("--- ตารางเปรียบเทียบคะแนน ---")
print(df_compare[['student_id', 'q1_diff', 'q2_diff', 'total_diff']])

# บันทึกเป็นไฟล์ Excel เพื่อนำไปวิเคราะห์ต่อ
df_compare.to_excel('score_comparison_report.xlsx', index=False)
print("\nบันทึกไฟล์ score_comparison_report.xlsx เรียบร้อยแล้ว")