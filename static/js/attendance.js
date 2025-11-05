// Attendance page functionality
function filterStudents() {
    const searchInput = document.getElementById('searchInput').value.toLowerCase();
    const rows = document.querySelectorAll('.student-row');
    
    rows.forEach(row => {
        const name = row.querySelector('td:nth-child(2)').textContent.toLowerCase();
        const rollno = row.querySelector('td:nth-child(1)').textContent.toLowerCase();
        if (name.includes(searchInput) || rollno.includes(searchInput)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function filterAttendanceHistory() {
    const nameInput = document.getElementById('nameSearch').value.toLowerCase();
    const dateInput = document.getElementById('dateSearch').value;
    const rows = document.querySelectorAll('.history-row');
    
    rows.forEach(row => {
        const name = row.querySelector('td:nth-child(2)').textContent.toLowerCase();
        const date = row.querySelector('td:nth-child(1)').textContent;
        
        const nameMatch = name.includes(nameInput);
        const dateMatch = !dateInput || date.includes(dateInput);
        
        if (nameMatch && dateMatch) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function checkAll(status) {
    const checkboxes = document.querySelectorAll('input[name="present"]');
    checkboxes.forEach(checkbox => {
        checkbox.checked = status;
    });
}

// Save attendance with animation
async function saveAttendance(event) {
    event.preventDefault();
    const form = document.getElementById('attendance-form');
    const formData = new FormData(form);
    
    try {
        const response = await fetch('/save_attendance', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            showSuccessMessage('Attendance saved successfully!');
            setTimeout(() => {
                location.reload();
            }, 2000);
        } else {
            showErrorMessage('Failed to save attendance');
        }
    } catch (error) {
        showErrorMessage('Error saving attendance');
    }
}

function showSuccessMessage(message) {
    const notification = document.createElement('div');
    notification.className = 'notification success';
    notification.textContent = message;
    document.body.appendChild(notification);
    setTimeout(() => notification.remove(), 3000);
}

function showErrorMessage(message) {
    const notification = document.createElement('div');
    notification.className = 'notification error';
    notification.textContent = message;
    document.body.appendChild(notification);
    setTimeout(() => notification.remove(), 3000);
}

// Initialize event listeners
document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('attendance-form');
    if (form) {
        form.addEventListener('submit', saveAttendance);
    }
    
    const nameSearch = document.getElementById('nameSearch');
    const dateSearch = document.getElementById('dateSearch');
    if (nameSearch && dateSearch) {
        nameSearch.addEventListener('input', filterAttendanceHistory);
        dateSearch.addEventListener('input', filterAttendanceHistory);
    }
});