import sqlite3
import pandas as pd

DB_PATH = r'e:\time_table\instance\instance\moulya_college.db'
EXCEL_PATH = r'e:\time_table\all_student_data.xlsx'

def check_mixed():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Check students who still have the old format
    cursor.execute("SELECT roll_number, name FROM student WHERE roll_number NOT LIKE 'U05%'")
    old_students = cursor.fetchall()
    print(f"Students still using old IDs: {len(old_students)}")
    if old_students:
        print("First 10 examples:")
        for r, n in old_students[:10]:
            print(f"  {r} -> {n}")
            
    # 2. Check for duplicates that might cause UNIQUE constraint failure
    df = pd.read_excel(EXCEL_PATH)
    counts = df['Reg Number'].value_counts()
    dupes = counts[counts > 1]
    if not dupes.empty:
        print("\nDuplicates found in EXCEL Reg Numbers (Warning):")
        print(dupes.head())
        
    conn.close()

if __name__ == "__main__":
    check_mixed()
