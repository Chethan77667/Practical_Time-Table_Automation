import pandas as pd
import sqlite3
from datetime import datetime, timedelta
import os

EXCEL_PATH = r'e:\time_table\all_student_data.xlsx'
DB_PATH = r'e:\time_table\instance\instance\moulya_college.db'

def get_bca_students():
    """Extracts BCA students from the Database."""
    return search_students()

def get_lab_subjects():
    """Extracts subjects containing 'Lab' from DB."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        query = "SELECT name, code, semester, year, id FROM subject WHERE name LIKE '%Lab%'"
        cursor.execute(query)
        subjects = []
        for row in cursor.fetchall():
            subjects.append({
                'name': row[0],
                'code': row[1],
                'semester': row[2],
                'year': row[3],
                'id': row[4]
            })
        conn.close()
        return subjects
    except Exception as e:
        print(f"Error reading DB: {e}")
        return []

def get_courses():
    """Fetches all BCA courses from DB."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, code FROM course WHERE is_active = 1 AND name LIKE '%BCA%'")
        courses = [{'id': row[0], 'name': row[1], 'code': row[2]} for row in cursor.fetchall()]
        conn.close()
        return courses
    except Exception as e:
        print(f"Error fetching courses: {e}")
        return []

def search_students(course_id=None, subject_id=None, search_query=None):
    """Searches BCA students and their assigned lab subjects."""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Base query: Only BCA courses, aggregate lab subjects
        query = """
            SELECT 
                s.roll_number, 
                s.name as student_name, 
                c.name as course_name, 
                s.current_semester,
                GROUP_CONCAT(sub.name, ', ') as assigned_subjects
            FROM student s
            JOIN course c ON s.course_id = c.id
            LEFT JOIN student_enrollment se ON s.id = se.student_id
            LEFT JOIN subject sub ON se.subject_id = sub.id AND sub.name LIKE '%Lab%'
            WHERE c.name LIKE '%BCA%'
        """
        params = []
        
        if course_id:
            if ',' in str(course_id):
                ids = course_id.split(',')
                placeholders = ', '.join(['?'] * len(ids))
                query += f" AND s.course_id IN ({placeholders})"
                params.extend(ids)
            else:
                query += " AND s.course_id = ?"
                params.append(course_id)
        
        if subject_id:
            query += " AND se.subject_id = ?"
            params.append(subject_id)
            
        if search_query:
            query += " AND (s.name LIKE ? OR s.roll_number LIKE ?)"
            params.append(f"%{search_query}%")
            params.append(f"%{search_query}%")
            
        query += " GROUP BY s.id ORDER BY s.roll_number ASC"
        
        cursor.execute(query, params)
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    except Exception as e:
        print(f"Error searching students: {e}")
        return []

def add_student(data):
    """Adds a new student to the database."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO student (roll_number, name, course_id, academic_year, current_semester, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (data['roll_number'], data['name'], data['course_id'], data['academic_year'], data['semester']))
        
        student_id = cursor.lastrowid
        
        # If a lab subject was selected, enroll them
        if data.get('subject_id'):
            cursor.execute("""
                INSERT INTO student_enrollment (student_id, subject_id, academic_year, is_active)
                VALUES (?, ?, ?, 1)
            """, (student_id, data['subject_id'], data['academic_year']))
            
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error adding student: {e}")
        return False

def remove_student_subject(roll_number, subject_name):
    """Removes a specific subject enrollment for a student."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get student ID from roll number
        cursor.execute("SELECT id FROM student WHERE roll_number = ?", (roll_number,))
        student_row = cursor.fetchone()
        if not student_row:
            return False
        student_id = student_row[0]
        
        # Get the specific subject ID that this student is enrolled in with this name
        cursor.execute("""
            SELECT se.subject_id 
            FROM student_enrollment se
            JOIN subject su ON se.subject_id = su.id
            WHERE se.student_id = ? AND su.name = ?
        """, (student_id, subject_name))
        
        subject_row = cursor.fetchone()
        if not subject_row:
            return False
        subject_id = subject_row[0]
        
        # Delete enrollment
        cursor.execute("DELETE FROM student_enrollment WHERE student_id = ? AND subject_id = ?", (student_id, subject_id))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error removing subject: {e}")
        return False

def add_student_subject(roll_number, subject_id):
    """Adds a specific subject enrollment for an existing student."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get student ID from roll number
        cursor.execute("SELECT id FROM student WHERE roll_number = ?", (roll_number,))
        student_row = cursor.fetchone()
        if not student_row:
            return False
        student_id = student_row[0]
        
        # Check if already enrolled
        cursor.execute("SELECT id FROM student_enrollment WHERE student_id = ? AND subject_id = ?", (student_id, subject_id))
        if cursor.fetchone():
            return True # Already enrolled
            
        # Get current academic year (or use a default)
        cursor.execute("SELECT academic_year FROM student WHERE id = ?", (student_id,))
        year = cursor.fetchone()[0]
        
        # Insert enrollment
        cursor.execute("""
            INSERT INTO student_enrollment (student_id, subject_id, academic_year, is_active)
            VALUES (?, ?, ?, 1)
        """, (student_id, subject_id, year))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error adding subject: {e}")
        return False

def create_subject(data):
    """Adds a new subject to the database."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO subject (name, code, course_id, semester, year, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (data['name'], data['code'], data['course_id'], data['semester'], data['year']))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error creating subject: {e}")
        return False

def delete_subject(subject_id):
    """Permanently deletes a subject and its enrollments."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Delete enrollments first
        cursor.execute("DELETE FROM student_enrollment WHERE subject_id = ?", (subject_id,))
        # Delete attendance records
        cursor.execute("DELETE FROM attendance_record WHERE subject_id = ?", (subject_id,))
        # Delete marks
        cursor.execute("DELETE FROM student_marks WHERE subject_id = ?", (subject_id,))
        # Delete subject assignments
        cursor.execute("DELETE FROM subject_assignment WHERE subject_id = ?", (subject_id,))
        # Delete subject
        cursor.execute("DELETE FROM subject WHERE id = ?", (subject_id,))
        
        conn.commit()
        conn.close()
        return {'success': True}
    except Exception as e:
        print(f"Error deleting subject: {e}")
        return {'success': False, 'error': str(e)}

def get_repeaters():
    """Returns a list of all students enrolled in subjects from different semesters."""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # A repeater is someone whose student.current_semester != subject.semester
        query = """
            SELECT 
                s.roll_number, 
                s.name as student_name, 
                c.name as course_name, 
                sub.name as subject_name,
                sub.id as subject_id,
                sub.semester as sub_sem,
                s.current_semester as stu_sem
            FROM student s
            JOIN student_enrollment se ON s.id = se.student_id
            JOIN subject sub ON se.subject_id = sub.id
            JOIN course c ON s.course_id = c.id
            WHERE s.current_semester != sub.semester
            ORDER BY s.roll_number ASC
        """
        cursor.execute(query)
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return results
    except Exception as e:
        print(f"Error fetching repeaters: {e}")
        return []

def generate_timetable_logic(start_date_str, labs_config, queue):
    """
    Parallel Year-Based Logic with Student Conflict Resolution:
    Schedules students while ensuring no student is double-booked in the same session.
    """
    current_date = datetime.strptime(start_date_str, '%Y-%m-%d')
    timetable = []
    
    # Sessions configuration
    sessions = [
        {'name': 'Morning', 'time': '9.00 AM.-12.00 PM'},
        {'name': 'Afternoon', 'time': '1.00 PM.-4.00 PM'}
    ]
    current_session_idx = 0
    
    # Get DB connection
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build work items: subject_work = [ {id, name, year_key, students: [...], course_name, is_done}, ... ]
    subject_work = []
    
    for entry in queue:
        # Infer year from courseName
        y_key = "3" if "III" in entry['courseName'] else ("2" if "II" in entry['courseName'] else "1")
        
        for sub_entry in entry['subjects']:
            # Fetch ALL students enrolled in ANY subject with this NAME and SEMESTER.
            # We don't restrict s.course_id here because repeaters might be from higher classes (III BCA student in I BCA Lab).
            # Instead, we SORT them so the primary year students come first.
            c_ids = entry['courseIds']
            placeholders = ', '.join(['?'] * len(c_ids))
            
            # SORTING: 
            # 1. Primary Year check: (s.course_id NOT IN (...)) -> Students in these courses get 0, others get 1.
            # 2. Repeater check: (s.current_semester != sub.semester) -> Matches get 0, mismatches get 1.
            # 3. Roll number numerical sort.
            
            query = f"""
                SELECT DISTINCT s.roll_number, s.name, s.current_semester, sub.semester as subject_semester, s.course_id
                FROM student s
                JOIN student_enrollment se ON s.id = se.student_id
                JOIN subject sub ON se.subject_id = sub.id
                WHERE (sub.name = ? OR (sub.code = ? AND sub.code != ''))
                  AND (s.course_id IN ({placeholders}) OR s.current_semester > sub.semester)
                ORDER BY 
                    (s.course_id NOT IN ({placeholders})) ASC, 
                    (s.current_semester != sub.semester) ASC, 
                    s.roll_number ASC
            """
            
            # Need to get semester and code from the selected subject entry
            cursor.execute("SELECT semester, code FROM subject WHERE id = ?", (sub_entry['id'],))
            sub_row = cursor.fetchone()
            semester = sub_row[0] if sub_row else 1
            sub_code = sub_row[1] if sub_row else ""

            # Execute with both name and code as potential matches, plus filtering and sorting by class
            cursor.execute(query, (sub_entry['name'], sub_code, *c_ids, *c_ids))
                
            students = [dict(row) for row in cursor.fetchall()]
            
            print(f"DEBUG: Found {len(students)} students for combined subject {sub_entry['name']} in {entry['courseName']}")
            
            if students:
                subject_work.append({
                    'id': sub_entry['id'], # Keep original ID for locking
                    'name': sub_entry['name'],
                    'code': sub_code,
                    'year_key': y_key,
                    'course_name': entry['courseName'],
                    'semester': semester,
                    'students': students,
                    'is_done': False
                })

    conn.close()

    if not subject_work:
        print("DEBUG: No students found for any subjects in the queue.")
        return []

    # helper to check if anything is left to schedule
    def has_work():
        return any(not sw['is_done'] for sw in subject_work)

    # helper to move to next session/day
    def advance_time(date, s_idx):
        s_idx += 1
        if s_idx >= len(sessions):
            s_idx = 0
            date += timedelta(days=1)
            while date.weekday() == 6: date += timedelta(days=1)
        return date, s_idx

    limit = 0
    max_limit = 5000 
    
    # Tracking for Year-Daily locking (One Section per Year per Day)
    # year_daily_lock: { date_str: { year_key: course_name } }
    year_daily_lock = {}

    while has_work() and limit < max_limit:
        limit += 1
        curr_session_name = sessions[current_session_idx]['name']
        curr_date_str = current_date.strftime('%Y-%m-%d')
        
        # Track students and subjects assigned in THIS session (to prevent double booking and encourage parallel subjects)
        students_busy_this_session = set()
        subjects_busy_this_session = set()

        if curr_date_str not in year_daily_lock:
            year_daily_lock[curr_date_str] = {}
        
        # Track subjects that were fully completed in this session to avoid double-processing
        subjects_completed_this_session = set()

        for lab_name, cfg in labs_config.items():
            if cfg['preferredSession'] != 'both' and cfg['preferredSession'] != curr_session_name:
                continue
                
            y_pref = cfg['preferredYear']
            
            # Find a subject to process for this lab
            target_sw = None
            
            # PARALLEL SUBJECT SELECTION + DYNAMIC BATCHING:
            # We skip busy students but still try to fill the lab with available ones.
            
            def find_target_sw():
                # We prioritize subjects in the order they appear in the queue
                for sw in subject_work:
                    if sw['is_done']: continue
                    
                    # Respect lab year preference if set
                    if y_pref != 'all' and sw['year_key'] != y_pref: continue
                    
                    # Check if students are available (not busy in another lab this session)
                    available = [s for s in sw['students'] if s['roll_number'] not in students_busy_this_session]
                    if not available: continue
                    
                    return sw, available
                return None, None

            # Find the first available subject based on priority and lab config
            target_sw, available_students = find_target_sw()
            
            # Fallback for 'all' labs if preferred year is empty
            if not target_sw and y_pref != 'all':
                y_pref = 'all' # Temporarily broaden search to any year
                target_sw, available_students = find_target_sw()

            if target_sw and available_students:
                # Take a batch of students
                batch_size = cfg['capacity']
                batch = available_students[:batch_size]
                
                # Update subject work state
                target_sw['students'] = [s for s in target_sw['students'] if s['roll_number'] not in [b['roll_number'] for b in batch]]
                if not target_sw['students']:
                    target_sw['is_done'] = True
                    subjects_completed_this_session.add(target_sw['id'])
                
                # Mark assigned students as busy for this session
                for st in batch:
                    students_busy_this_session.add(st['roll_number']) 
                    # Add to final results
                    timetable.append({
                        'Date': current_date.strftime('%d/%m/%Y'),
                        'Session': curr_session_name,
                        'Time': sessions[current_session_idx]['time'],
                        'Lab': cfg.get('name', lab_name),
                        'Subject': f"{target_sw['name']} [{target_sw['code']}]" if (target_sw.get('code') and target_sw['code'].strip()) else target_sw['name'],
                        'Semester': target_sw['semester'],
                        'Reg Number': st['roll_number'],
                        'Student Name': st['name'],
                        'Reg No. (Display)': st['roll_number'], # For consistency
                        'Class': target_sw['course_name'],
                        'Course': target_sw['course_name']
                    })
 
        current_date, current_session_idx = advance_time(current_date, current_session_idx)
        
    print(f"DEBUG: Generation finished with {len(timetable)} entries after {limit} iterations")
    return timetable


if __name__ == "__main__":
    # Test
    print("Testing data extraction...")
    print(f"BCA Students Found: {len(get_bca_students())}")
    print(f"Lab Subjects Found: {len(get_lab_subjects())}")
