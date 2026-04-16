import pandas as pd
import sqlite3
import os

DB_PATH = r'e:\time_table\instance\instance\moulya_college.db'
EXCEL_PATH = r'e:\time_table\all_student_data.xlsx'

def update_reg_numbers():
    if not os.path.exists(EXCEL_PATH):
        print("Excel file not found")
        return

    df = pd.read_excel(EXCEL_PATH)
    # Target columns: 'Reg Number', 'Roll Number', 'Student Name'
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    updates = 0
    errors = 0
    
    for _, row in df.iterrows():
        new_reg = str(row['Reg Number']).strip()
        old_roll = str(row['Roll Number']).strip()
        name = str(row['Student Name']).strip()
        
        # Try to find and update the student
        # We match by Name AND Old Roll to be safe
        try:
            cursor.execute("""
                UPDATE student 
                SET roll_number = ? 
                WHERE (roll_number = ? OR name = ?) 
                AND roll_number != ?
            """, (new_reg, old_roll, name, new_reg))
            
            if cursor.rowcount > 0:
                updates += cursor.rowcount
        except Exception as e:
            print(f"Error updating {name}: {e}")
            errors += 1
            
    conn.commit()
    conn.close()
    print(f"Update finished. Records updated: {updates}. Errors: {errors}")

if __name__ == "__main__":
    update_reg_numbers()
