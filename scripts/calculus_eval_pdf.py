# ==============================================================================
# วิธีรันโปรแกรมผ่าน Terminal (ตรวจสอบให้แน่ใจว่า Terminal อยู่ในโฟลเดอร์ scripts/)
# คำสั่งรัน:
# python grader.py --input ../raw_exams/section_1.pdf --output ../graded_results/section_1_scores.json
# ==============================================================================

import os
import sys
import argparse
import requests
import base64
import json
import time
import csv
from datetime import datetime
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
    pdf_base64 = encode_pdf(input_pdf_path)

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

    # --- เริ่มจับเวลา ---
    start_time = time.time()

    response = requests.post(URL, headers=headers, json=payload)

    # --- สิ้นสุดการจับเวลา ---
    end_time = time.time()
    processing_time = end_time - start_time

    # 6. แสดงผลลัพธ์และบันทึกไฟล์
    if response.status_code == 200:
        result_data = response.json()
        ai_response_text = result_data["candidates"][0]["content"]["parts"][0]["text"]
        
        # ดึงข้อมูล Token
        usage = result_data.get("usageMetadata", {})
        prompt_tokens = usage.get("promptTokenCount", 0)
        output_tokens = usage.get("candidatesTokenCount", 0)
        total_tokens = usage.get("totalTokenCount", 0)
        
        # บันทึกผลลัพธ์เป็นไฟล์ JSON
        try:
            parsed_json = json.loads(ai_response_text)
            with open(output_json_path, "w", encoding="utf-8") as f:
                json.dump(parsed_json, f, ensure_ascii=False, indent=4)
            print(f"✅ บันทึกผลลัพธ์ลงไฟล์ '{output_json_path}' สำเร็จ!")
        except json.JSONDecodeError:
            print("❌ ข้อผิดพลาด: ผลลัพธ์จาก AI ไม่ใช่ JSON ที่ถูกต้อง")
            with open(str(output_json_path) + ".error.txt", "w", encoding="utf-8") as f:
                f.write(ai_response_text)

        # --- ส่วนที่เพิ่มเข้ามา: บันทึก Log การใช้งาน ---
        # กำหนดให้ไฟล์ log อยู่ในโฟลเดอร์เดียวกับไฟล์ output
        log_file_path = output_json_path.parent / "api_usage_log.csv"
        file_exists = log_file_path.exists()
        
        with open(log_file_path, "a", encoding="utf-8", newline="") as csvfile:
            writer = csv.writer(csvfile)
            # ถ้าเพิ่งสร้างไฟล์ครั้งแรก ให้เขียน Header ก่อน
            if not file_exists:
                writer.writerow(["Timestamp", "Input_File", "Processing_Time_Sec", "Input_Tokens", "Output_Tokens", "Total_Tokens"])
            
            # บันทึกข้อมูลของรอบนี้
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            writer.writerow([
                current_time, 
                input_pdf_path.name, 
                f"{processing_time:.2f}", 
                prompt_tokens, 
                output_tokens, 
                total_tokens
            ])
            
        print(f"📊 สรุปการทำงาน: ใช้เวลา {processing_time:.2f} วินาที | ใช้ไปทั้งหมด {total_tokens} Tokens")
        print(f"📝 บันทึกประวัติการใช้งานลงใน '{log_file_path}' แล้ว")
                
    else:
        print(f"\nเกิดข้อผิดพลาด (Status Code: {response.status_code})")
        print(response.text)

if __name__ == "__main__":
    # 1. ตั้งค่าตัวรับคำสั่งจาก Terminal
    parser = argparse.ArgumentParser(description="โปรแกรมตรวจข้อสอบแคลคูลัสด้วย Vertex AI\nตัวอย่างการใช้งาน: python calculus_eval_pdf.py --input ../raw_exams/section_1.pdf --output ../graded_results/section_1_scores.json")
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

    