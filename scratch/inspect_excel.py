import pandas as pd
import os

template_path = r'e:\time_table\BCA SEMESTER LAB EXAM - DECEMBER-2025.xlsx'
if os.path.exists(template_path):
    df = pd.read_excel(template_path)
    print("Columns:", df.columns.tolist())
    print("\nFirst 5 rows:")
    print(df.head().to_string())
else:
    print("Template not found")
