from flask import Flask, render_template, request, send_file, jsonify
import pandas as pd
from data_processor import get_bca_students, get_lab_subjects, generate_timetable_logic, get_courses, search_students, add_student, remove_student_subject, add_student_subject, create_subject, delete_subject, get_repeaters
import os
import time
from datetime import datetime
import xlsxwriter
from fpdf import FPDF
import io
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib import colors

app = Flask(__name__)

# Ensure exports directory exists
os.makedirs('exports', exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/students')
def api_students():
    students = get_bca_students()
    return jsonify(students)

@app.route('/api/subjects')
def api_subjects():
    subjects = get_lab_subjects()
    return jsonify(subjects)

@app.route('/api/courses')
def api_courses():
    courses = get_courses()
    return jsonify(courses)

@app.route('/api/students/search')
def api_search_students():
    course_id = request.args.get('course_id')
    subject_id = request.args.get('subject_id')
    query = request.args.get('q')
    students = search_students(course_id, subject_id, query)
    return jsonify(students)

@app.route('/api/student/add', methods=['POST'])
def api_add_student():
    data = request.json
    success = add_student(data)
    return jsonify({'success': success})

@app.route('/api/repeaters')
def api_get_repeaters():
    return jsonify(get_repeaters())

@app.route('/api/student/remove-subject', methods=['POST'])
def api_remove_subject():
    data = request.json
    success = remove_student_subject(data['roll_number'], data['subject_name'])
    return jsonify({'success': success})

@app.route('/api/student/add-subject', methods=['POST'])
def api_add_subject():
    data = request.json
    success = add_student_subject(data['roll_number'], data['subject_id'])
    return jsonify({'success': success})

@app.route('/api/subject/create', methods=['POST'])
def api_create_subject():
    data = request.json
    success = create_subject(data)
    return jsonify({'success': success})

@app.route('/api/subject/delete', methods=['DELETE'])
def api_delete_subject():
    subject_id = request.args.get('id')
    success = delete_subject(subject_id)
    return jsonify({'success': success})
@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    start_date = data.get('startDate')
    labs_config = data.get('labsConfig')  # {'LAB1': 12, 'LAB2': 15, ...}
    queue = data.get('queue') # List of {courseId, courseName, subjects: [{id, name}]}
    
    timetable = generate_timetable_logic(start_date, labs_config, queue)
    
    df = pd.DataFrame(timetable)
    df.to_csv('exports/current_timetable.csv', index=False)
    
    return jsonify({'success': True, 'count': len(timetable)})

@app.route('/export/excel')
def export_excel():
    csv_path = 'exports/current_timetable.csv'
    if not os.path.exists(csv_path) or os.stat(csv_path).st_size == 0:
        return "No data found in the generated timetable.", 400
    
    df = pd.read_csv(csv_path)
    
    # Aggregate data to match template style (one row per lab/session batch)
    aggregated = []
    # Group by unique session slots
    # Group by unique session slots - Add Semester to grouping if present
    group_cols = ['Date', 'Time', 'Subject', 'Lab', 'Course']
    if 'Semester' in df.columns:
        group_cols.append('Semester')
        
    groups = df.groupby(group_cols, sort=False)
    
    # Track batch counts to keep them consecutive for each Class/Subject combination
    global_batch_counts = {}
    
    # Helper for Roman Semesters
    roman_sems = {1: 'I', 2: 'II', 3: 'III', 4: 'IV', 5: 'V', 6: 'VI', 7: 'VII', 8: 'VIII'}

    for (date, time, subject, lab, course, *rest), group in groups:
        semester = rest[0] if rest else None
        
        # Smart register number grouping logic
        def get_formatted_ranges(regs):
            if not regs: return ""
            import re
            parts = []
            for r in regs:
                match = re.search(r'(.*?)(\d+)$', str(r))
                if match:
                    parts.append({'full': r, 'pre': match.group(1), 'num': int(match.group(2))})
                else:
                    parts.append({'full': r, 'pre': r, 'num': -999})
            
            res = []
            if not parts: return ""
            start = parts[0]
            prev = parts[0]
            
            for i in range(1, len(parts)):
                curr = parts[i]
                if curr['pre'] == prev['pre'] and curr['num'] == prev['num'] + 1:
                    prev = curr
                else:
                    if start['full'] == prev['full']: res.append(str(start['full']))
                    else: res.append(f"{start['full']} - {prev['full']}")
                    start = curr
                    prev = curr
            if start['full'] == prev['full']: res.append(str(start['full']))
            else: res.append(f"{start['full']} - {prev['full']}")
            return ", ".join(res)

        reg_range = get_formatted_ranges(group['Reg Number'].tolist())
            
        # Subject and Course-specific key for batch numbering per year group
        batch_key = f"{course}_{subject}"
        global_batch_counts[batch_key] = global_batch_counts.get(batch_key, 0) + 1
        batch_no = global_batch_counts[batch_key]

        # Extract Roman Numeral from the course name (e.g., "III BCA" -> "III")
        # to format Batch No. as "III - B1" or "II - B1"
        import re
        roman_match = re.match(r'^(I{1,3}|IV|V|VI)\b', str(course), re.IGNORECASE)
        roman_prefix = f"{roman_match.group(1).upper()} - " if roman_match else ""
        
        # Format Class as "III BCA (V SEM)"
        display_class = str(course)
        if semester:
            sem_roman = roman_sems.get(int(semester), str(semester))
            display_class = f"{course} ({sem_roman} SEM)"

        aggregated.append({
            'Date & Time': f"{date}\n{time}",
            'Subject Name': subject,
            'Batch No.': f"{roman_prefix}B{batch_no}", 
            'Class': display_class,
            'LAB': lab,
            'Reg. Nos.': reg_range,
            'No. of Students': len(group)
        })
    
    agg_df = pd.DataFrame(aggregated)
    excel_path = 'exports/BCA_Lab_Timetable.xlsx'
    
    writer = pd.ExcelWriter(excel_path, engine='xlsxwriter')
    # Set header=False here because we write headers manually with custom styling later
    agg_df.to_excel(writer, index=False, header=False, startrow=4, sheet_name='Timetable') # Start data at row 5
    
    workbook = writer.book
    worksheet = writer.sheets['Timetable']
    
    # Styles
    title_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 12})
    university_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 14})
    header_format = workbook.add_format({
        'bold': True, 'align': 'center', 'valign': 'vcenter', 'fg_color': 'black',
        'font_color': 'white', 'border': 1, 'text_wrap': True, 'font_size': 12
    })
    cell_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter', 'text_wrap': True})
    batch_no_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter', 'text_wrap': True, 'font_color': '#BF6B26', 'bold': True})
    reg_no_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter', 'text_wrap': True}) 
    
    # Headers manually
    headers = ['Date & Time', 'Subject Name', 'Batch No.', 'Class', 'LAB', 'Reg. Nos.', 'No. of Students']
    for col_num, header in enumerate(headers):
        worksheet.write(3, col_num, header, header_format) # Row 4
    
    # Titles (Rows 1-3)
    worksheet.merge_range('A1:G1', 'MANGALORE UNIVERSITY', university_format)
    worksheet.merge_range('A2:G2', 'TIME TABLE FOR PRACTICAL EXAMINATION FOR BCA II/IV/VI SEMESTER - MAY 2026', title_format)
    worksheet.merge_range('A3:G3', 'EXAMINATION CENTRE: DR. B. B. HEGDE FIRST GRADE COLLEGE, KUNDAPURA', title_format)
    
    # Set heights for titles
    worksheet.set_row(0, 25)
    worksheet.set_row(1, 20)
    worksheet.set_row(2, 20)
    
    # Apply row data formatting and row heights
    for row_idx in range(len(agg_df)):
        worksheet.set_row(row_idx + 4, 70) 
        for col_idx in range(len(headers)):
            val = agg_df.iloc[row_idx, col_idx]
            if col_idx == 2: fmt = batch_no_format
            elif col_idx == 5: fmt = reg_no_format
            else: fmt = cell_format
            worksheet.write(row_idx + 4, col_idx, val, fmt)
            
    # Dynamic column widths
    for i, col in enumerate(agg_df.columns):
        series = agg_df[col]
        max_len = max(
            series.astype(str).map(len).max() if not series.empty else 0,
            len(str(col))
        ) + 2
        
        # Adjust for wrapping and importance
        if i == 5: width = 60 # Reg Nos - Extra Wide and Wrapped for clarity
        elif i == 0: width = 20 # Date
        elif i == 1: width = 25 # Subject
        else: width = min(max_len, 30)
        
        worksheet.set_column(i, i, width)
    
    writer.close()
    return send_file(excel_path, as_attachment=True)

@app.route('/api/convert/excel-to-pdf', methods=['POST'])
def api_convert_excel_to_pdf():
    if 'file' not in request.files:
        return "No file uploaded", 400
    
    file = request.files['file']
    if not file.filename.endswith('.xlsx'):
        return "Invalid file type. Please upload .xlsx", 400

    try:
        # Load the excel
        df_full = pd.read_excel(file, header=None, engine='openpyxl')
        
        if len(df_full) < 4:
            return "Invalid Excel format. Not enough rows detected.", 400

        # Extract Titles
        title1 = str(df_full.iloc[0, 0]) if not pd.isna(df_full.iloc[0, 0]) else ""
        title2 = str(df_full.iloc[1, 0]) if not pd.isna(df_full.iloc[1, 0]) else ""
        title3 = str(df_full.iloc[2, 0]) if not pd.isna(df_full.iloc[2, 0]) else ""
        
        headers = df_full.iloc[3].tolist()
        df_data = df_full.iloc[4:].reset_index(drop=True)
        
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=landscape(A4),
            rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20
        )
        elements = []
        
        # Styles
        styles = getSampleStyleSheet()
        title1_style = ParagraphStyle('T1', parent=styles['Normal'], alignment=TA_CENTER, fontSize=14, fontName='Helvetica-Bold', spaceAfter=2)
        title2_style = ParagraphStyle('T2', parent=styles['Normal'], alignment=TA_CENTER, fontSize=11, fontName='Helvetica-Bold', spaceAfter=2)
        
        header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10, fontName='Helvetica-Bold', textColor=colors.white)
        cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10, fontName='Helvetica')
        batch_style = ParagraphStyle('BatchStyle', parent=styles['Normal'], alignment=TA_CENTER, fontSize=9, fontName='Helvetica-Bold', textColor=colors.HexColor('#BF6B26'))
        reg_style = ParagraphStyle('RegStyle', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10, fontName='Helvetica', leading=12)
        strength_style = ParagraphStyle('StrengthStyle', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10, fontName='Helvetica-Bold')

        # Header Sections
        elements.append(Paragraph(title1, title1_style))
        elements.append(Paragraph(title2, title2_style))
        elements.append(Paragraph(title3, title2_style))
        elements.append(Spacer(1, 15))
        
        # Process Table Data
        formatted_data = []
        # Add Headers
        formatted_data.append([Paragraph(str(h), header_style) for h in headers])
        
        # Add Body Rows
        for _, row in df_data.iterrows():
            if row.isnull().all(): continue
            row_cells = []
            row_vals = [str(x) if not pd.isna(x) else "" for x in row[:7]]
            
            for i, val in enumerate(row_vals):
                text = val.replace('\n', '<br/>')
                if i == 2: # Batch No
                    row_cells.append(Paragraph(text, batch_style))
                elif i == 5: # Reg Nos
                    row_cells.append(Paragraph(text, reg_style))
                elif i == 6: # Strength / No of Students
                    row_cells.append(Paragraph(text, strength_style))
                else:
                    row_cells.append(Paragraph(text, cell_style))
            formatted_data.append(row_cells)
            
        # Column Widths (A4 landscape total width is ~842. Margins 20+20=40. Content 802.)
        col_widths = [100, 120, 50, 80, 100, 292, 60]
        
        table = Table(formatted_data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.black),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('GRID', (0, 0), (-1, 0), 0.5, colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        elements.append(table)
        
        # Signature Section
        elements.append(Spacer(1, 40))
        
        sig_data = [
            [
                Paragraph("__________________________<br/>Faculty Co-ordinators", title2_style),
                Paragraph("__________________________<br/>HOD", title2_style),
                Paragraph("__________________________<br/>Principal", title2_style)
            ]
        ]
        sig_table = Table(sig_data, colWidths=[260, 260, 260])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        
        elements.append(sig_table)
        
        doc.build(elements)
        buffer.seek(0)
        
        return send_file(
            buffer, 
            as_attachment=True, 
            download_name="BCA_Lab_Timetable.pdf", 
            mimetype='application/pdf'
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Conversion Error: {str(e)}", 500

if __name__ == '__main__':
    import time
    app.run(debug=True, port=5000)
