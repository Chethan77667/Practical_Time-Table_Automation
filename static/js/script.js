function openModal(id) {
    const modal = document.getElementById(id);
    modal.style.display = 'flex';
    
    if (id === 'studentModal') {
        populateFilters();
        searchStudents();
    } else if (id === 'generatorModal') {
        showGenStep(1);
        generateLabInputs();
        populateQueueForms();
    } else if (id === 'addStudentModal') {
        populateAddForm();
    } else if (id === 'globalSubjectModal') {
        loadGlobalSubjects();
        populateGlobalSubjectCourses();
    } else if (id === 'repeaterModal') {
        populateRepForm();
    } else if (id === 'repeaterListModal') {
        loadRepeaterList();
    }
}

function closeModal(id) {
    document.getElementById(id).style.display = 'none';
    if (id === 'generatorModal') {
        document.getElementById('status').style.display = 'none';
        document.getElementById('generateBtn').style.display = 'block';
    }
}

async function populateFilters() {
    const courseSelect = document.getElementById('filterCourse');
    const subjectSelect = document.getElementById('filterSubject');
    
    // Fetch courses and group by Year (Consolidated)
    const coursesRes = await fetch('/api/courses');
    const courses = await coursesRes.json();
    
    // Grouping: { "III BCA": [1, 2], ... }
    const grouped = {};
    courses.forEach(c => {
        const base = c.name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || c.name;
        if (!grouped[base]) grouped[base] = [];
        grouped[base].push(c.id);
    });

    courseSelect.innerHTML = '<option value="">Select Class (Course)</option>';
    Object.keys(grouped).sort().forEach(label => {
        const opt = document.createElement('option');
        opt.value = grouped[label].join(','); // Comma separated IDs
        opt.textContent = label;
        courseSelect.appendChild(opt);
    });

    // Fetch lab subjects
    const subjectsRes = await fetch('/api/subjects');
    const subjects = await subjectsRes.json();
    subjectSelect.innerHTML = '<option value="">Select Lab Subject</option>';
    subjects.forEach(s => {
        const opt = document.createElement('option');
        opt.value = s.id;
        opt.textContent = s.name;
        subjectSelect.appendChild(opt);
    });
}

async function searchStudents() {
    const courseId = document.getElementById('filterCourse').value;
    const subjectId = document.getElementById('filterSubject').value;
    const query = document.getElementById('studentSearch').value;
    const body = document.getElementById('studentBody');

    body.innerHTML = '<tr><td colspan="4" style="text-align:center;">Searching...</td></tr>';
    
    try {
        const url = `/api/students/search?course_id=${courseId}&subject_id=${subjectId}&q=${query}`;
        const response = await fetch(url);
        const students = await response.json();
        
        body.innerHTML = '';
        if (students.length === 0) {
            body.innerHTML = '<tr><td colspan="4" style="text-align:center;">No students found</td></tr>';
            return;
        }

        students.forEach(s => {
            const tr = document.createElement('tr');
            
            // Create tags for subjects
            const subjectsList = s.assigned_subjects ? s.assigned_subjects.split(', ') : [];
            const tagsHtml = subjectsList.map(sub => `
                <span class="subject-tag">
                    ${sub}
                    <button class="remove-tag" onclick="removeSubjectFromStudent('${s.roll_number}', '${sub}')">&times;</button>
                </span>
            `).join('');

            tr.innerHTML = `
                <td>${s.roll_number}</td>
                <td>${s.student_name}</td>
                <td>${s.course_name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || s.course_name}</td>
                <td class="subjects-cell">
                    ${tagsHtml || '<span style="color:var(--text-muted)">No assignments</span>'}
                    <button class="add-btn-mini" onclick="openSubjectManager('${s.roll_number}', '${s.student_name}')">+</button>
                </td>
            `;
            body.appendChild(tr);
        });
    } catch (e) {
        body.innerHTML = '<tr><td colspan="4" style="text-align:center; color:red;">Error searching students</td></tr>';
    }
}

async function removeSubjectFromStudent(rollNumber, subjectName, isRepeaterList = false) {
    if (!(await showConfirm(`Are you sure you want to remove the enrollment for ${subjectName}?`))) return;

    try {
        const response = await fetch('/api/student/remove-subject', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ roll_number: rollNumber, subject_name: subjectName })
        });
        const result = await response.json();
        if (result.success) {
            showToast(`Successfully removed: ${subjectName}`);
            // Refresh all relevant lists immediately
            await loadRepeaterList(); 
            searchStudents();
        } else {
            showToast('Failed to remove subject', 'error');
        }
    } catch (e) {
        showToast('System Error during removal', 'error');
    }
}

async function openSubjectManager(rollNumber, studentName) {
    const modal = document.getElementById('subjectManagerModal');
    document.getElementById('managerStudentName').textContent = studentName;
    document.getElementById('managerRollNumber').value = rollNumber;
    
    modal.style.display = 'flex';
    
    // Load subjects
    const subjectsRes = await fetch('/api/subjects');
    const allSubjects = await subjectsRes.json();
    
    // Load student's current subjects
    const studentRes = await fetch(`/api/students/search?q=${rollNumber}`);
    const studentData = await studentRes.json();
    const currentSubjects = studentData[0]?.assigned_subjects ? studentData[0].assigned_subjects.split(', ') : [];
    
    const container = document.getElementById('subjectChecklist');
    container.innerHTML = '';
    
    allSubjects.forEach(sub => {
        const codeInfo = sub.code ? ` [${sub.code}]` : '';
        const displayName = `${sub.name}${codeInfo}`;
        const isChecked = currentSubjects.some(cs => cs.includes(sub.name) && (sub.code ? cs.includes(sub.code) : true));
        
        const div = document.createElement('div');
        div.className = 'checklist-item';
        div.innerHTML = `
            <input type="checkbox" id="sub-${sub.id}" value="${sub.id}" ${isChecked ? 'checked' : ''}>
            <label for="sub-${sub.id}">${displayName} <small>(Sem ${sub.semester})</small></label>
        `;
        container.appendChild(div);
    });
}

async function saveSubjectChanges() {
    const rollNumber = document.getElementById('managerRollNumber').value;
    const checkboxes = document.querySelectorAll('#subjectChecklist input[type="checkbox"]');
    const container = document.getElementById('subjectChecklist');
    
    // Simple approach: Add all checked ones (the API handles duplicates)
    for (const cb of checkboxes) {
        if (cb.checked) {
            await fetch('/api/student/add-subject', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ roll_number: rollNumber, subject_id: cb.value })
            });
        } else {
            // If unchecked, remove it (we need subject name for my remove API)
            const label = container.querySelector(`label[for="${cb.id}"]`).textContent;
            await fetch('/api/student/remove-subject', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ roll_number: rollNumber, subject_name: label })
            });
        }
    }
    
    alert('Changes saved successfully!');
    closeModal('subjectManagerModal');
    searchStudents();
}

async function fetchSubjects(selectId) {
    const select = document.getElementById(selectId);
    select.innerHTML = '<option>Loading...</option>';
    
    try {
        const response = await fetch('/api/subjects');
        const subjects = await response.json();
        
        select.innerHTML = selectId === 'addSubjectSelect' ? '<option value="">None</option>' : '';
        subjects.forEach(sub => {
            const opt = document.createElement('option');
            opt.value = sub.id || sub.name;
            const codeInfo = sub.code ? ` [${sub.code}]` : '';
            opt.textContent = `${sub.name}${codeInfo} (Year ${sub.year}, Sem ${sub.semester})`;
            select.appendChild(opt);
        });
    } catch (e) {
        select.innerHTML = '<option>Error loading subjects</option>';
    }
}

async function populateAddForm() {
    const courseSelect = document.getElementById('addCourseSelect');
    const coursesRes = await fetch('/api/courses');
    const courses = await coursesRes.json();
    
    const grouped = {};
    courses.forEach(c => {
        const base = c.name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || c.name;
        if (!grouped[base]) grouped[base] = [];
        grouped[base].push(c.id);
    });

    courseSelect.innerHTML = '';
    Object.keys(grouped).sort().forEach(label => {
        const opt = document.createElement('option');
        opt.value = grouped[label][0]; // Pick first ID as default
        opt.textContent = label;
        courseSelect.appendChild(opt);
    });

    fetchSubjects('addSubjectSelect');
}

async function populateRepForm() {
    const courseSelect = document.getElementById('repCourseSelect');
    const coursesRes = await fetch('/api/courses');
    const courses = await coursesRes.json();
    
    const grouped = {};
    courses.forEach(c => {
        const base = c.name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || c.name;
        if (!grouped[base]) grouped[base] = [];
        grouped[base].push(c.id);
    });

    courseSelect.innerHTML = '<option value="">Select Course</option>';
    Object.keys(grouped).sort().forEach(label => {
        const opt = document.createElement('option');
        opt.value = grouped[label].join(','); // Use comma separated for filtering
        opt.textContent = label;
        courseSelect.appendChild(opt);
    });
}

async function populateRepSubjects() {
    const subSelect = document.getElementById('repSubjectSelect');
    const courseValues = document.getElementById('repCourseSelect').value;
    const selectedIds = courseValues ? courseValues.split(',') : [];

    subSelect.innerHTML = '<option>Loading...</option>';
    
    const response = await fetch('/api/subjects');
    const subjects = await response.json();
    
    subSelect.innerHTML = '<option value="">Select Repeater Subject</option>';
    
    // Filter subjects by selected year courses if any
    const filtered = selectedIds.length > 0 
        ? subjects.filter(s => selectedIds.includes(s.course_id?.toString()) || !s.course_id)
        : subjects;

    // Deduplicate by name + code
    const unique = [];
    const seen = new Set();
    filtered.forEach(s => {
        const key = `${s.name.toLowerCase()}_${s.code || ''}`;
        if(!seen.has(key)) { unique.push(s); seen.add(key); }
    });

    unique.forEach(sub => {
        const opt = document.createElement('option');
        opt.value = sub.id;
        const codeInfo = sub.code ? ` [${sub.code}]` : '';
        opt.textContent = `${sub.name}${codeInfo} (Year ${sub.year}, Sem ${sub.semester})`;
        subSelect.appendChild(opt);
    });
}

async function checkRepeaterExists() {
    const roll = document.getElementById('repRollNumber').value;
    if (!roll) return;

    try {
        const res = await fetch(`/api/students/search?q=${roll}`);
        const students = await res.json();
        const student = students.find(s => s.roll_number.toLowerCase() === roll.toLowerCase());

        if (student) {
            document.getElementById('repName').value = student.student_name;
            
            // Try to select the correct course in the dropdown
            const courseSelect = document.getElementById('repCourseSelect');
            const cleanCourseName = student.course_name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || student.course_name;
            
            for (let i = 0; i < courseSelect.options.length; i++) {
                if (courseSelect.options[i].text.toUpperCase() === cleanCourseName.toUpperCase()) {
                    courseSelect.selectedIndex = i;
                    populateRepSubjects();
                    break;
                }
            }
            showToast('Existing student details loaded');
        }
    } catch (e) {
        console.error(e);
    }
}

async function addNewRepeater() {
    const roll_number = document.getElementById('repRollNumber').value;
    const name = document.getElementById('repName').value;
    const course_id = document.getElementById('repCourseSelect').value;
    const subject_id = document.getElementById('repSubjectSelect').value;

    if (!roll_number || !name || !course_id || !subject_id) {
        showToast('Please fill all fields', 'error');
        return;
    }

    try {
        // First check if student exists
        const searchRes = await fetch(`/api/students/search?q=${roll_number}`);
        const existing = await searchRes.json();

        // Exact match check (search results are partial matches)
        const exactMatch = existing.find(s => s.roll_number.toLowerCase() === roll_number.toLowerCase());

        // Helper to clear form
        const clearForm = () => {
            document.getElementById('repRollNumber').value = '';
            document.getElementById('repName').value = '';
            document.getElementById('repCourseSelect').selectedIndex = 0;
            document.getElementById('repSubjectSelect').innerHTML = '<option value="">Select Repeater Subject</option>';
        };

        if (exactMatch) {
            const response = await fetch('/api/student/add-subject', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ roll_number, subject_id })
            });
            const res = await response.json();
            if (res.success) {
                showToast('Repeater subject assigned to existing student!');
                clearForm();
                closeModal('repeaterModal');
                searchStudents();
            } else {
                showToast(res.error || 'Failed to assign repeater subject', 'error');
            }
        } else {
            // Create new student and enroll
            const payload = {
                roll_number,
                name,
                course_id: course_id.split(',')[0],
                semester: 1, 
                academic_year: 2025,
                subject_id
            };
            const response = await fetch('/api/student/add', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const res = await response.json();
            if (res.success) {
                showToast('Repeater student enrolled successfully!');
                clearForm();
                closeModal('repeaterModal');
                searchStudents();
            } else {
                showToast(res.error || 'Failed to enroll repeater student', 'error');
            }
        }
    } catch (e) {
        console.error(e);
        showToast('System Error: ' + e.message, 'error');
    }
}

// Advanced Generator Logic
let executionQueue = JSON.parse(localStorage.getItem('executionQueue') || '[]');

function showGenStep(n) {
    document.getElementById('generatorSteps').style.display = 'block';
    document.getElementById('genStatus').style.display = 'none';
    document.getElementById('finalGenerateBtn').style.display = 'block';
    document.getElementById('finalGenerateBtn').disabled = false;
    document.getElementById('finalGenerateBtn').textContent = 'Generate System Timetable';
    
    document.querySelectorAll('.gen-step').forEach(s => s.classList.remove('active'));
    document.getElementById(`genStep${n}`).classList.add('active');
}

function generateLabInputs() {
    const count = parseInt(document.getElementById('genLabCount').value) || 0;
    localStorage.setItem('genLabCount', count);
    const body = document.getElementById('labAssignmentBody');
    body.innerHTML = '';
    
    // Load saved lab configs if any
    const savedLabs = JSON.parse(localStorage.getItem('labsConfig') || '{}');

    for (let i = 1; i <= count; i++) {
        const labId = `LAB${i}`;
        const saved = savedLabs[labId] || { name: `Lab ${i}`, capacity: 15, preferredYear: 'all', preferredSession: 'both' };
        
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><input type="text" class="lab-name-input" data-lab="${labId}" value="${saved.name || 'Lab ' + i}" style="width:180px; font-weight:bold; background:transparent; border:none; color:white; border-bottom:1px dashed rgba(255,255,255,0.2);" onchange="saveLabsToLocal()"></td>
            <td><input type="number" class="lab-cap-input" data-lab="${labId}" value="${saved.capacity}" style="width:80px;" onchange="saveLabsToLocal()"></td>
            <td>
                <select class="lab-batch-select" data-lab="${labId}" onchange="saveLabsToLocal()">
                    <option value="all" ${saved.preferredYear === 'all' ? 'selected' : ''}>Any / Distributed</option>
                    <option value="1" ${saved.preferredYear === '1' ? 'selected' : ''}>I Year (BCA)</option>
                    <option value="2" ${saved.preferredYear === '2' ? 'selected' : ''}>II Year (BCA)</option>
                    <option value="3" ${saved.preferredYear === '3' ? 'selected' : ''}>III Year (BCA)</option>
                </select>
            </td>
            <td>
                <select class="lab-session-select" data-lab="${labId}" onchange="saveLabsToLocal()">
                    <option value="both" ${saved.preferredSession === 'both' ? 'selected' : ''}>Both Sessions</option>
                    <option value="Morning" ${saved.preferredSession === 'Morning' ? 'selected' : ''}>Morning Only</option>
                    <option value="Afternoon" ${saved.preferredSession === 'Afternoon' ? 'selected' : ''}>Afternoon Only</option>
                </select>
            </td>
        `;
        body.appendChild(tr);
    }
}

function saveLabsToLocal() {
    const labsConfig = {};
    document.querySelectorAll('.lab-cap-input').forEach(i => {
        const labId = i.dataset.lab;
        const nameInput = document.querySelector(`.lab-name-input[data-lab="${labId}"]`);
        labsConfig[labId] = {
            name: nameInput ? nameInput.value : `Lab ${labId.replace('LAB','')}`,
            capacity: parseInt(i.value),
            preferredYear: document.querySelector(`.lab-batch-select[data-lab="${labId}"]`).value,
            preferredSession: document.querySelector(`.lab-session-select[data-lab="${labId}"]`).value
        };
    });
    localStorage.setItem('labsConfig', JSON.stringify(labsConfig));
}

async function populateQueueForms() {
    // Populate Course list - Grouped by Year
    const courseRes = await fetch('/api/courses');
    const courses = await courseRes.json();
    const courseSelect = document.getElementById('queueCourse');
    
    // Grouping logic: "I BCA A", "I BCA B" -> "I BCA"
    const grouped = {};
    courses.forEach(c => {
        const yearMatch = c.name.match(/^(I+|[123])\s*BCA/i);
        if (yearMatch) {
            const label = yearMatch[0].toUpperCase();
            if (!grouped[label]) grouped[label] = [];
            grouped[label].push(c.id);
        }
    });

    courseSelect.innerHTML = '<option value="">Select Year (Class)</option>';
    Object.keys(grouped).sort().forEach(label => {
        const opt = document.createElement('option');
        opt.value = grouped[label].join(','); // Store all IDs as comma separated
        opt.textContent = label;
        courseSelect.appendChild(opt);
    });

    // Listen for course change to filter subjects
    courseSelect.onchange = async () => {
        const selectedIds = courseSelect.value.split(','); // Get IDs to filter subjects
        if (!selectedIds[0]) return;

        // Load subjects
        const subRes = await fetch('/api/subjects');
        const subjects = await subRes.json();
        const subSelect = document.getElementById('queueSubjectSelect');
        subSelect.innerHTML = '<option value="">Select Subject</option>';
        
        // Filter subjects that belong to ANY of these course IDs
        const relevantSubjects = subjects.filter(s => selectedIds.includes(s.course_id?.toString()) || !s.course_id);

        // Deduplicate subjects by name + code
        const uniqueSubs = [];
        const seen = new Set();
        relevantSubjects.forEach(s => {
            const key = `${s.name.toLowerCase()}_${s.code || ''}`;
            if (!seen.has(key)) {
                uniqueSubs.push(s);
                seen.add(key);
            }
        });

        uniqueSubs.forEach(s => {
            const opt = document.createElement('option');
            opt.value = s.id;
            opt.dataset.name = s.name;
            opt.dataset.code = s.code || "";
            const codeInfo = s.code ? ` [${s.code}]` : '';
            opt.textContent = `${s.name}${codeInfo} (Sem ${s.semester})`;
            subSelect.appendChild(opt);
        });
    };
    
    renderQueue();
}

function addBatchToQueue() {
    const courseSelect = document.getElementById('queueCourse');
    const subSelect = document.getElementById('queueSubjectSelect');
    
    if (!courseSelect.value || !subSelect.value) {
        showToast("Please select both a Year and a Subject", "error");
        return;
    }

    const courseIds = courseSelect.value.split(',');
    const courseName = courseSelect.options[courseSelect.selectedIndex].text;
    const subId = subSelect.value;
    const selOpt = subSelect.options[subSelect.selectedIndex];
    const subName = selOpt.dataset.name || selOpt.text;
    const subCode = selOpt.dataset.code || "";
    
    const newItem = {
        courseIds,
        courseName,
        subjects: [{ id: subId, name: subName, code: subCode }]
    };

    executionQueue.push(newItem);
    localStorage.setItem('executionQueue', JSON.stringify(executionQueue));
    
    renderQueue();
    showToast(`Added ${subName} to queue!`);
}

function renderQueue() {
    const list = document.getElementById('executionQueueList');
    if (!list) return;

    if (executionQueue.length === 0) {
        list.innerHTML = '<p style="text-align:center; padding:2rem; color:var(--text-muted)">Queue is empty</p>';
        return;
    }

    list.innerHTML = '';
    executionQueue.forEach((item, index) => {
        const div = document.createElement('div');
        div.className = 'queue-item';
        div.style.cssText = "display:flex; justify-content:space-between; align-items:center; padding:0.75rem; background:rgba(255,255,255,0.05); border-radius:8px; margin-bottom:0.5rem; border:1px solid rgba(255,255,255,0.1);";
        
        const subj = item.subjects[0];
        const displaySub = subj.code ? `${subj.name} [${subj.code}]` : subj.name;

        div.innerHTML = `
            <div>
                <h5 style="margin:0; color:var(--secondary);">${index + 1}. ${item.courseName}</h5>
                <span style="font-size:0.85rem; opacity:0.8;">Subject: ${displaySub}</span>
            </div>
            <button class="remove-tag" onclick="removeFromQueue(${index})" style="background:rgba(255,0,0,0.1); color:#ff4444; border:none; padding:4px 8px; border-radius:4px; cursor:pointer;">&times;</button>
        `;
        list.appendChild(div);
    });
}

function removeFromQueue(index) {
    executionQueue.splice(index, 1);
    localStorage.setItem('executionQueue', JSON.stringify(executionQueue));
    renderQueue();
}

async function runAdvancedGeneration() {
    const btn = document.getElementById('finalGenerateBtn');
    const status = document.getElementById('genStatus');
    
    const labsConfig = {};
    document.querySelectorAll('.lab-cap-input').forEach(i => {
        const labId = i.dataset.lab;
        const nameInput = document.querySelector(`.lab-name-input[data-lab="${labId}"]`);
        labsConfig[labId] = {
            name: nameInput ? nameInput.value : `Lab ${labId.replace('LAB','')}`,
            capacity: parseInt(i.value),
            preferredYear: document.querySelector(`.lab-batch-select[data-lab="${labId}"]`).value,
            preferredSession: document.querySelector(`.lab-session-select[data-lab="${labId}"]`).value
        };
    });

    const payload = {
        startDate: document.getElementById('examStartDate').value,
        labsConfig: labsConfig,
        queue: executionQueue
    };

    if (executionQueue.length === 0) {
        showToast("Queue is empty!", "error");
        return;
    }

    btn.disabled = true;
    btn.textContent = 'Generating full schedule...';

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const res = await response.json();
        if (res.success) {
            document.getElementById('generatorSteps').style.display = 'none';
            status.style.display = 'flex';
            btn.style.display = 'none';
        }
    } catch (e) {
        alert('Generation failed');
        btn.disabled = false;
        btn.textContent = 'Generate System Timetable';
    }
}

async function addNewStudent() {
    const payload = {
        roll_number: document.getElementById('addRollNumber').value,
        name: document.getElementById('addName').value,
        course_id: document.getElementById('addCourseSelect').value,
        semester: document.getElementById('addSemester').value,
        academic_year: document.getElementById('addYear').value,
        subject_id: document.getElementById('addSubjectSelect').value
    };

    if (!payload.roll_number || !payload.name) {
        showToast('Please fill roll number and name', 'error');
        return;
    }

    try {
        const response = await fetch('/api/student/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const res = await response.json();
        if (res.success) {
            showToast('Student added successfully!');
            closeModal('addStudentModal');
            searchStudents();
        } else {
            showToast('Failed to add student', 'error');
        }
    } catch (e) {
        showToast('Error adding student', 'error');
    }
}

async function generateTimetable() {
    const btn = document.getElementById('generateBtn');
    const status = document.getElementById('status');
    
    const payload = {
        startDate: document.getElementById('startDate').value,
        subject: document.getElementById('subjectSelect').value,
        labCount: document.getElementById('labCount').value,
        slots: document.getElementById('slots').value
    };
    
    btn.disabled = true;
    btn.textContent = 'Generating...';
    
    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const result = await response.json();
        if (result.success) {
            btn.style.display = 'none';
            status.style.display = 'block';
        }
    } catch (e) {
        showToast('Generation failed', 'error');
        btn.disabled = false;
        btn.textContent = 'Generate Schedule';
    }
}

async function loadGlobalSubjects() {
    const list = document.getElementById('globalSubjectList');
    list.innerHTML = '<div>Loading...</div>';
    
    const response = await fetch('/api/subjects');
    const subjects = await response.json();
    
    list.innerHTML = '';
    subjects.forEach(sub => {
        const div = document.createElement('div');
        div.className = 'checklist-item';
        div.style.justifyContent = 'space-between';
        div.innerHTML = `
            <span>${sub.name} <small style="color:var(--text-muted)">(${sub.code})</small></span>
            <button class="remove-tag" onclick="deleteGlobalSubject('${sub.id}', '${sub.name}')">Delete &times;</button>
        `;
        list.appendChild(div);
    });
}

async function populateGlobalSubjectCourses() {
    const select = document.getElementById('newSubCourse');
    const response = await fetch('/api/courses');
    const courses = await response.json();
    
    const grouped = {};
    courses.forEach(c => {
        const base = c.name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || c.name;
        if (!grouped[base]) grouped[base] = [];
        grouped[base].push(c.id);
    });

    select.innerHTML = '<option value="">Select Course</option>';
    Object.keys(grouped).sort().forEach(label => {
        const opt = document.createElement('option');
        opt.value = grouped[label][0]; // Pick first ID
        opt.textContent = label;
        select.appendChild(opt);
    });
}

async function createNewGlobalSubject() {
    const payload = {
        name: document.getElementById('newSubName').value,
        code: document.getElementById('newSubCode').value,
        course_id: document.getElementById('newSubCourse').value,
        semester: document.getElementById('newSubSem').value,
        year: 2025 // Default
    };

    if (!payload.name || !payload.course_id) {
        alert('Name and Course are required');
        return;
    }

    const response = await fetch('/api/subject/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    
    if ((await response.json()).success) {
        showToast('Subject added to system!');
        loadGlobalSubjects();
        // Clear inputs
        document.getElementById('newSubName').value = '';
        document.getElementById('newSubCode').value = '';
    }
}

async function deleteGlobalSubject(id, name) {
    if (!(await showConfirm(`PERMANENTLY DELETE "${name}" from the entire system? This cannot be undone.`))) return;
    
    const response = await fetch(`/api/subject/delete?id=${id}`, {
        method: 'DELETE'
    });
    
    if ((await response.json()).success) {
        showToast('Subject deleted permanently!');
        loadGlobalSubjects();
    }
}

// Close modal when clicking outside
window.onclick = function(event) {
    const modals = document.querySelectorAll('.modal');
    modals.forEach(m => {
        if (event.target == m) {
            closeModal(m.id);
        }
    });
}

function showToast(message, type = 'success') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icon = type === 'success' ? '✅' : '❌';
    
    toast.innerHTML = `
        <span class="toast-icon">${icon}</span>
        <span class="toast-message">${message}</span>
    `;
    
    container.appendChild(toast);
    
    // Auto remove
    setTimeout(() => {
        toast.classList.add('fade-out');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

let confirmResolve = null;

function showConfirm(message) {
    document.getElementById('confirmMessage').textContent = message;
    document.getElementById('confirmModal').style.display = 'flex';
    return new Promise((resolve) => {
        confirmResolve = resolve;
    });
}

function handleConfirm(choice) {
    document.getElementById('confirmModal').style.display = 'none';
    if (confirmResolve) {
        confirmResolve(choice);
        confirmResolve = null;
    }
}

async function loadRepeaterList() {
    const body = document.getElementById('repeaterListBody');
    body.innerHTML = '<tr><td colspan="4" style="text-align:center;">Loading...</td></tr>';
    
    try {
        const response = await fetch('/api/repeaters');
        const list = await response.json();
        
        body.innerHTML = '';
        if (list.length === 0) {
            body.innerHTML = '<tr><td colspan="4" style="text-align:center;">No repeaters enrolled yet</td></tr>';
            return;
        }

        list.forEach(r => {
            const tr = document.createElement('tr');
            // Clean/shorten course name
            const displayCourse = r.course_name.match(/^(I+|[123])\s*BCA/i)?.[0].toUpperCase() || r.course_name;
            tr.innerHTML = `
                <td>${r.roll_number}</td>
                <td>${r.student_name}</td>
                <td>${displayCourse}</td>
                <td>${r.subject_name}</td>
                <td style="text-align:right;">
                    <button class="remove-tag" onclick="removeSubjectFromStudent('${r.roll_number}', '${r.subject_name}', true)">Remove</button>
                </td>
            `;
            body.appendChild(tr);
        });
    } catch (e) {
        body.innerHTML = '<tr><td colspan="4" style="text-align:center; color:red;">Error loading list</td></tr>';
    }
}

async function processExcelToPdf() {
    const fileInput = document.getElementById('excelFileInput');
    const btn = document.querySelector('#converterModal .btn-add');

    if (!fileInput.files || fileInput.files.length === 0) {
        showToast('Please select an Excel file first', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    const originalText = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Processing... Please wait';
    showToast('Converting Excel to PDF... This may take a moment');

    try {
        const response = await fetch('/api/convert/excel-to-pdf', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errText = await response.text();
            throw new Error(errText || 'Conversion failed');
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `Timetable_Final_${new Date().getTime()}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        
        showToast('PDF Downloaded successfully!');
        closeModal('converterModal');
    } catch (e) {
        console.error(e);
        showToast('Error: ' + e.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = originalText;
    }
}
