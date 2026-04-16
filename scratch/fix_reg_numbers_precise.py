import pandas as pd
import sqlite3
import os

DB_PATH = r'e:\time_table\instance\instance\moulya_college.db'
EXCEL_PATH = r'e:\time_table\all_student_data.xlsx'

def fix_reg_numbers():
    if not os.path.exists(EXCEL_PATH): return

    df = pd.read_excel(EXCEL_PATH)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    updates = 0
    
    for _, row in df.iterrows():
        new_reg = str(row['Reg Number']).strip()
        old_roll = str(row['Roll Number']).strip()
        
        # USE ONLY OLD ROLL NUMBER AS KEY
        cursor.execute("UPDATE student SET roll_number = ? WHERE roll_number = ? AND roll_number != ?", (new_reg, old_roll, new_reg))
        updates += cursor.rowcount
            
    conn.commit()
    conn.close()
    print(f"Fixed {updates} records using precise Roll Number matching.")

if __name__ == "__main__":
    fix_reg_numbers()
