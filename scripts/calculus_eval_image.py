import os
import sys
import argparse
import requests
import base64
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# 1. ตั้งค่า API Key และ URL ของ Vertex AI
# (เปลี่ยนจาก streamGenerateContent เป็น generateContent เพื่อรับ JSON แบบก้อนเดียวจบ)
API_KEY = os.getenv("VERTEXAI_API_KEY")
MODEL_NAME = "gemini-2.5-pro" # แนะนำให้ใช้ pro สำหรับการตรวจคณิตศาสตร์ หากอาจารย์บังคับ flash-lite ก็เปลี่ยนได้ครับ
URL = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{MODEL_NAME}:generateContent?key={API_KEY}"

# 2. ฟังก์ชันสำหรับแปลงรูปภาพเป็น Base64
def encode_image(image_path):
    try:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except FileNotFoundError:
        print(f"image not found: {image_path}")
        exit()

# 2. ฟังก์ชันแปลงไฟล์ PDF เป็น Base64
def encode_pdf(file_path):
    try:
        with open(file_path, "rb") as pdf_file:
            return base64.b64encode(pdf_file.read()).decode('utf-8')
    except FileNotFoundError:
        print(f"file not found: {file_path}")
        exit()

def grade_exam_pdf(input_pdf_path, output_json_path):
    # แปลงไฟล์ข้อสอบ
    # image_base64 = encode_image("exam_paper.png")
    pdf_base64 = encode_pdf("408E.pdf")

    # 3. เตรียม Prompt เกณฑ์การให้คะแนน (ใช้ตัวเดิมที่เราคุยกันได้เลย)
    prompt_text = """Act as a precise Calculus grader and extract data from all student exam papers in the provided files. 
    For every student detected, identify their "student_id" and extract the specific handwritten answers they entered into each designated blank/box. 
    Evaluate these answers based on the following grading criteria: 

    Q13.1 if answer=1/7 give 1pt, answer=7 give 0.5pts
    Q13.2 if answer=1/3 give 1pt, answer=3 give 0.5pts
    Q13.3 if answer=36 give 1pt
    Q13.4
        - block1 if answer=[-2,-2] or (-2,-2) or -2 give 1pt
        - block2 if answer=(-infinity,infinity) give 1pt, answer=infinity give 0.5 pts
    Q13.5 
        - block1 if answer=8 give 1pt
        - block2 if answer=-1/8 give 2pts, answer=1/8 give 1 pt
    Q14
        - block1 if answer=n give 1.5pt
        - block2 if answer=(n^2-n)/2 give 1.5pts, answer=n(n-1) give 1pts
        - block3 if answer=3/4 give 1.5pts
    Q15
        - block1 if answer=4n+2 give 1 pt
        - block2 if answer=3 give 0.5 pts
        - block3 if answer=21 give 0.5 pts
        - block4 if answer=55 give 0.5 pts
        - block5 if answer=105 give 0.5 pts

    Return the results STRICTLY as a JSON Array (a list of objects) using the exact structure shown below. 
    Do not include any markdown formatting like ```json, greetings, or other explanations.

    [
    {
        "student_id": "Extracted Student ID",
        "pages_found": [1, 2],
        "questions": [
        {
            "question_number": "1",
            "score": 1.0,
            "reasoning": "Brief explanation of why this score was given"
        },
        {
            "question_number": "2",
            "score": 1.5,
            "reasoning": "Brief explanation of the steps found and graded"
        }
        ],
        "total_score": 2.5
    }
    ]
    """

    # 4. สร้าง Payload (ข้อมูลที่จะส่งไป) ให้ตรงกับโครงสร้างของ Vertex AI
    # payload = {
    #     "contents": [
    #         {
    #             "role": "user",
    #             "parts": [
    #                 {
    #                     "text": prompt_text
    #                 },
    #                 {
    #                     "inlineData": {
    #                         "mimeType": "image/jpeg", # เปลี่ยนตามนามสกุลไฟล์จริง เช่น image/png
    #                         "data": image_base64
    #                     }
    #                 }
    #             ]
    #         }
    #     ],
    #     # ตั้งค่าให้ AI ตอบกลับมาเป็น JSON และไม่หลอน (temperature = 0)
    #     "generationConfig": {
    #         "temperature": 0.0,
    #         "responseMimeType": "application/json"
    #     }
    # }

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": prompt_text
                    },
                    {
                        "inlineData": {
                            "mimeType": "application/pdf", # ระบุว่าเป็นไฟล์ PDF
                            "data": pdf_base64
                        }
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json"
        }
    }

    # 5. ยิง Request ไปที่ Vertex AI
    print("กำลังส่งข้อมูลผ่าน Vertex AI API... (อาจใช้เวลาสักครู่)")
    headers = {"Content-Type": "application/json"}
    response = requests.post(URL, headers=headers, json=payload)

    # 6. แสดงผลลัพธ์และบันทึกไฟล์
    if response.status_code == 200:
        result_data = response.json()
        # ดึงข้อความ JSON ที่ AI ตอบกลับมา (สถานะเป็น String)
        ai_response_text = result_data["candidates"][0]["content"]["parts"][0]["text"]
        
        print("\n--- ผลลัพธ์การตรวจข้อสอบ ---")
        print(ai_response_text)

        # --- โค้ดส่วนที่เพิ่มเข้ามาสำหรับ SAVE ไฟล์ JSON ---
        try:
            # 1. แปลง String ให้เป็น Python List/Dictionary ก่อนเพื่อจัดฟอร์แมต
            parsed_json = json.loads(ai_response_text)
            
            # 2. เปิดไฟล์เพื่อเขียน (โหมด 'w')
            # ใช้ ensure_ascii=False เพื่อให้รองรับภาษาไทยในฟิลด์ "reasoning"
            # ใช้ indent=4 เพื่อให้ไฟล์ JSON จัดย่อหน้าสวยงาม อ่านง่าย
            with open("ai_results.json", "w", encoding="utf-8") as f:
                json.dump(parsed_json, f, ensure_ascii=False, indent=4)
                
            print("\n✅ บันทึกผลลัพธ์ลงไฟล์ 'ai_results.json' สำเร็จแล้ว!")
            
        except json.JSONDecodeError:
            # ดักจับ Error ในกรณีที่ AI ตอบกลับมาผิดฟอร์แมตและไม่ใช่ JSON ที่สมบูรณ์
            print("\n❌ ข้อผิดพลาด: ผลลัพธ์จาก AI ไม่ใช่รูปแบบ JSON ที่ถูกต้อง")
            # เซฟเป็นไฟล์ Text ธรรมดาไว้ดูว่า AI ตอบอะไรมาผิดแปลกไป
            with open("ai_results_error.txt", "w", encoding="utf-8") as f:
                f.write(ai_response_text)
                
    else:
        print(f"\nเกิดข้อผิดพลาด (Status Code: {response.status_code})")
        print(response.text)

if __name__ == "__main__":
    # 1. ตั้งค่าตัวรับคำสั่งจาก Terminal
    parser = argparse.ArgumentParser(description="โปรแกรมตรวจข้อสอบแคลคูลัสด้วย Vertex AI")
    parser.add_argument("-i", "--input", required=True, help="ที่อยู่ของไฟล์ PDF นำเข้า (เช่น ../data/exam_sec1.pdf)")
    parser.add_argument("-o", "--output", required=True, help="ที่อยู่ของไฟล์ JSON ผลลัพธ์ (เช่น ../results/score_sec1.json)")
    
    args = parser.parse_args()

    # 2. แปลงข้อความที่รับมาให้เป็นออบเจกต์ Path
    input_file = Path(args.input)
    output_file = Path(args.output)

    # 3. ตรวจสอบความถูกต้องก่อนเริ่มรัน AI (ช่วยประหยัดเงินและเวลา)
    if not input_file.exists():
        print(f"❌ ข้อผิดพลาด: ไม่พบไฟล์ข้อสอบที่ {input_file}")
        print("กรุณาตรวจสอบชื่อไฟล์หรือโฟลเดอร์อีกครั้ง")
        exit(1) # หยุดการทำงานทันที

    # 4. สร้างโฟลเดอร์สำหรับไฟล์ Output อัตโนมัติ (ถ้ายังไม่มี)
    # ตัวอย่าง: ถ้าสั่งเซฟไปที่ ../results/score.json แตกลืมสร้างโฟลเดอร์ results บรรทัดนี้จะสร้างให้เอง
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # 5. เรียกใช้งานฟังก์ชันหลัก
    grade_exam_pdf(input_file, output_file)

    