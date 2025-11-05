from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import json, os, datetime

app = Flask(__name__)
app.secret_key = 'your-fixed-secret-key-here'  # Using a fixed key instead of random
app.permanent_session_lifetime = datetime.timedelta(days=5)  # Sessions last 5 days
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

USER_FILE = "users.json"
CLASS_FILE = "class.json"
ATTEND_FILE = "attendance.json"
ACTIVITIES_FILE = "activities.json"

@app.before_request
def before_request():
    if 'user' in session:
        users = load_data(USER_FILE)
        if session['user'] not in users:
            session.clear()
            flash('Session expired. Please login again.')
            return redirect(url_for('start'))

@app.context_processor
def inject_user_info():
    if "user" in session:
        users = load_data(USER_FILE)
        user_info = users.get(session["user"], {})
        return {"user_info": user_info}
    return {"user_info": {}}

def get_attendance_history(class_name, start_date=None, end_date=None):
    attendance = load_data(ATTEND_FILE)
    users = load_data(USER_FILE)
    history = []
    
    if class_name not in attendance:
        return history
        
    class_attendance = attendance[class_name]
    
    for date, records in class_attendance.items():
        if start_date and date < start_date:
            continue
        if end_date and date > end_date:
            continue
            
        if isinstance(records, dict):
            # Handle the new format
            for student, status in records.items():
                if isinstance(status, dict):
                    history.append({
                        "date": date,
                        "student_name": student,
                        "status": "Present" if status.get("status") == "present" else "Absent",
                        "marked_by": status.get("marked_by", "Unknown"),
                        "time": status.get("time", "Unknown")
                    })
                else:
                    history.append({
                        "date": date,
                        "student_name": student,
                        "status": "Present" if status == "present" else "Absent",
                        "marked_by": "System",
                        "time": "Unknown"
                    })
        elif isinstance(records, list):
            # Handle the old format
            for student in users:
                if users[student].get("class") == class_name:
                    history.append({
                        "date": date,
                        "student_name": student,
                        "status": "Present" if student in records else "Absent",
                        "marked_by": "System",
                        "time": "Unknown"
                    })
                    
    return sorted(history, key=lambda x: (x["date"], x["student_name"]), reverse=True)
CLASS_FILE = "class.json"
ATTEND_FILE = "attendance.json"

def load_data(file):
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump({}, f)
    with open(file, "r") as f:
        return json.load(f)

def save_data(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=2)

SCHEDULE_FILE = "schedule.json"

def get_next_class(class_name):
    schedules = load_data(SCHEDULE_FILE)
    if class_name not in schedules:
        return {"subject": "No Class", "time": ""}
        
    today = datetime.datetime.now().strftime("%A")
    current_time = datetime.datetime.now().time()
    
    day_schedule = schedules[class_name].get(today, [])
    for class_info in sorted(day_schedule, key=lambda x: datetime.datetime.strptime(x["time"], "%I:%M %p").time()):
        class_time = datetime.datetime.strptime(class_info["time"], "%I:%M %p").time()
        if class_time > current_time:
            return {"subject": class_info["subject"], "time": class_info["time"]}
    
    return {"subject": "No More Classes", "time": "Today"}

def calculate_attendance_stats(class_name):
    classes = load_data(CLASS_FILE)
    attendance = load_data(ATTEND_FILE)
    
    if class_name not in classes or class_name not in attendance:
        return {
            "today_attendance": 0,
            "today_present": 0,
            "total_students": 0,
            "weekly_attendance": 0
        }
    
    students = classes[class_name].get("students", [])
    total_students = len(students)
    
    if total_students == 0:
        return {
            "today_attendance": 0,
            "today_present": 0,
            "total_students": 0,
            "weekly_attendance": 0
        }
    
    # Calculate today's attendance
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_data = attendance[class_name].get(today, {})
    
    # Handle both dictionary and list formats for attendance
    if isinstance(today_data, dict):
        if 'present' in today_data and isinstance(today_data['present'], list):
            today_present = len(today_data['present'])
        else:
            today_present = sum(1 for s in students if today_data.get(s, "").lower() == "present")
    elif isinstance(today_data, list):
        today_present = len(today_data)
    else:
        today_present = 0
    
    today_percentage = (today_present / total_students) * 100 if total_students > 0 else 0
    
    # Calculate weekly attendance
    week_start = datetime.datetime.now() - datetime.timedelta(days=datetime.datetime.now().weekday())
    dates = [(week_start + datetime.timedelta(days=x)).strftime("%Y-%m-%d") for x in range(7)]
    
    total_present = 0
    days_with_attendance = 0
    
    for date in dates:
        if date in attendance[class_name]:
            days_with_attendance += 1
            day_data = attendance[class_name][date]
            
            # Handle different attendance data formats
            if isinstance(day_data, dict):
                if 'present' in day_data and isinstance(day_data['present'], list):
                    present_count = len(day_data['present'])
                else:
                    present_count = sum(1 for s in students if day_data.get(s, "").lower() == "present")
            elif isinstance(day_data, list):
                present_count = len(day_data)
            else:
                present_count = 0
                
            total_present += present_count
    
    weekly_percentage = (total_present / (total_students * max(days_with_attendance, 1))) * 100 if total_students > 0 else 0
    
    return {
        "today_attendance": round(today_percentage, 1),
        "today_present": today_present,
        "total_students": total_students,
        "weekly_attendance": round(weekly_percentage, 1)
    }

def get_curriculum_stats(class_name):
    activities = load_data("activities.json")
    class_activities = activities.get(class_name, {})
    
    # Calculate assignments stats
    assignments = class_activities.get('assignments', [])
    total_assignments = len(assignments)
    completed_assignments = sum(1 for a in assignments if a.get('status') == 'completed')
    pending_assignments = total_assignments - completed_assignments
    
    # Calculate projects stats
    projects = class_activities.get('projects', [])
    total_projects = len(projects)
    completed_projects = sum(1 for p in projects if p.get('status') == 'completed')
    upcoming_projects = sum(1 for p in projects if p.get('status') == 'upcoming')
    
    # Calculate activities stats
    class_act = class_activities.get('activities', [])
    total_activities = len(class_act)
    completed_activities = sum(1 for a in class_act if a.get('status') == 'completed')
    
    # Calculate sports stats
    sports = class_activities.get('sports', [])
    total_sports = len(sports)
    completed_sports = sum(1 for s in sports if s.get('status') == 'completed')
    next_sports = next((s for s in sports if s.get('status') == 'upcoming'), None)
    next_sports_event = f"Next: {next_sports['title']} - {next_sports['date']}" if next_sports else "No upcoming events"
    
    return {
        'total_assignments': total_assignments,
        'completed_assignments': completed_assignments,
        'pending_assignments': pending_assignments,
        'total_projects': total_projects,
        'completed_projects': completed_projects,
        'upcoming_projects': upcoming_projects,
        'total_activities': total_activities,
        'completed_activities': completed_activities,
        'total_sports': total_sports,
        'completed_sports': completed_sports,
        'next_sports_event': next_sports_event
    }
    attendance = load_data(ATTEND_FILE)
    
    if class_name not in classes or class_name not in attendance:
        return {
            "today_attendance": 0,
            "today_present": 0,
            "total_students": 0,
            "weekly_attendance": 0
        }
    
    students = classes[class_name].get("students", [])
    total_students = len(students)
    
    if total_students == 0:
        return {
            "today_attendance": 0,
            "today_present": 0,
            "total_students": 0,
            "weekly_attendance": 0
        }
    
    # Calculate today's attendance
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_data = attendance[class_name].get(today, {})
    today_present = sum(1 for s in students if today_data.get(s, "").lower() == "present")
    today_percentage = (today_present / total_students) * 100 if total_students > 0 else 0
    
    # Calculate weekly attendance
    week_start = datetime.datetime.now() - datetime.timedelta(days=datetime.datetime.now().weekday())
    dates = [(week_start + datetime.timedelta(days=x)).strftime("%Y-%m-%d") for x in range(7)]
    
    total_present = 0
    days_with_attendance = 0
    
    for date in dates:
        if date in attendance[class_name]:
            days_with_attendance += 1
            day_data = attendance[class_name][date]
            present_count = sum(1 for s in students if day_data.get(s, "").lower() == "present")
            total_present += present_count
    
    weekly_percentage = (total_present / (total_students * days_with_attendance)) * 100 if days_with_attendance > 0 else 0
    
    return {
        "today_attendance": round(today_percentage, 1),
        "today_present": today_present,
        "total_students": total_students,
        "weekly_attendance": round(weekly_percentage, 1)
    }

@app.route("/")
def start():
    # If user is already logged in, redirect to dashboard
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return render_template("start.html")

@app.route("/teacher_login", methods=["GET", "POST"])
def teacher_login():
    # If already logged in, redirect to dashboard
    if 'user' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == "POST":
        username = request.form.get("username", '').strip()
        password = request.form.get("password", '').strip()
        
        if not username or not password:
            flash("Please provide both username and password")
            return render_template("teacher_login.html")
            
        users = load_data(USER_FILE)
        user = users.get(username)
        
        if user and user.get("role") == "teacher":
            if check_password_hash(user["password"], password):
                session.clear()
                session["user"] = username
                session["role"] = "teacher"
                session.permanent = True
                flash("Welcome Teacher!")
                return redirect(url_for("dashboard"))
            else:
                app.logger.warning(f"Invalid password attempt for teacher: {username}")
                flash("Invalid password")
        else:
            app.logger.warning(f"Invalid teacher login attempt for username: {username}")
            flash("Invalid username or account type")
            
    return render_template("teacher_login.html")

@app.route("/schedule/<class_name>")
def schedule(class_name):
    if "user" not in session:
        return redirect(url_for("start"))
        
    schedules = load_data(SCHEDULE_FILE)
    class_schedule = schedules.get(class_name, {})
    current_day = datetime.datetime.now().strftime("%A")
    current_time = datetime.datetime.now().time()
    
    def is_current_class(class_time):
        try:
            time_obj = datetime.datetime.strptime(class_time, "%I:%M %p").time()
            time_diff = datetime.datetime.combine(datetime.date.today(), time_obj) - datetime.datetime.combine(datetime.date.today(), current_time)
            return abs(time_diff.total_seconds()) < 3600  # Within 1 hour
        except:
            return False
    
    return render_template("schedule.html",
                         class_name=class_name,
                         schedule=class_schedule,
                         role=session.get("role", ""),
                         username=session.get("user", ""),
                         current_day=current_day,
                         is_current_class=is_current_class)

@app.route("/api/schedule/<class_name>", methods=["POST"])
def update_schedule(class_name):
    if "user" not in session or session["role"] != "teacher":
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
        
    data = request.get_json()
    schedules = load_data(SCHEDULE_FILE)
    
    if class_name not in schedules:
        schedules[class_name] = {}
        
    if data["day"] not in schedules[class_name]:
        schedules[class_name][data["day"]] = []
        
    new_class = {
        "time": data["time"],
        "subject": data["subject"],
        "teacher": session["user"]
    }
    
    # Update or add new class
    day_schedule = schedules[class_name][data["day"]]
    updated = False
    for i, class_info in enumerate(day_schedule):
        if class_info["time"] == data["time"]:
            day_schedule[i] = new_class
            updated = True
            break
            
    if not updated:
        day_schedule.append(new_class)
        day_schedule.sort(key=lambda x: datetime.datetime.strptime(x["time"], "%I:%M %p").time())
    
    save_data(SCHEDULE_FILE, schedules)
    return jsonify({"status": "success"})

@app.route("/student_login", methods=["GET", "POST"])
def student_login():
    # If already logged in, redirect to dashboard
    if 'user' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == "POST":
        username = request.form.get("username", '').strip()
        password = request.form.get("password", '').strip()
        
        if not username or not password:
            flash("Please provide both username and password")
            return render_template("student_login.html")
            
        users = load_data(USER_FILE)
        user = users.get(username)
        
        if user and user.get("role") == "student":
            if check_password_hash(user["password"], password):
                session.clear()
                session["user"] = username
                session["role"] = "student"
                session.permanent = True
                # Set the student's class in the session
                if "class_name" in user:
                    session["active_class"] = user["class_name"]
                flash("Welcome Student!")
                return redirect(url_for("dashboard"))
            else:
                app.logger.warning(f"Invalid password attempt for student: {username}")
                flash("Invalid password")
        else:
            app.logger.warning(f"Invalid student login attempt for username: {username}")
            flash("Invalid username or account type")
            
    return render_template("student_login.html")

@app.route("/curriculum/<path:class_name>/activities", methods=['GET', 'POST'])
def curriculum_activities(class_name):
    if "user" not in session:
        return redirect(url_for("start"))
        
    activities = ensure_activities_structure(class_name)

    # Handle new activity submission
    if request.method == 'POST' and session.get('role') == 'teacher':
        date = request.form.get('date')
        note = request.form.get('note')
        item_type = request.form.get('item_type')
        title = request.form.get('title')

        if date and note:
            if item_type == 'activity':
                activities[class_name]['activities'][date] = note
            else:
                new_item = {
                    'title': title if title else 'Untitled',
                    'date' if item_type == 'report' else 'due': date,
                    'note': note
                }
                activities[class_name][item_type + 's'].append(new_item)
            
            save_data('activities.json', activities)
            flash(f'{item_type.capitalize()} added successfully!', 'success')
            return redirect(url_for('curriculum_activities', class_name=class_name))

    # Calculate statistics
    activity_items = activities[class_name].get('activities', {})
    if not isinstance(activity_items, dict):
        activity_items = {}
    
    stats = {
        'total': len(activity_items),
        'this_week': sum(1 for date in activity_items if isinstance(date, str) and is_this_week(date)),
        'completed': len([a for a in activity_items.values() if isinstance(a, dict) and a.get('completed', False)])
    }

    return render_template(
        "curriculum_activities.html",
        activities=activities[class_name],
        class_name=class_name,
        role=session.get('role'),
        stats=stats
    )

def is_this_week(date_str):
    try:
        date = datetime.datetime.strptime(date_str, '%Y-%m-%d')
        today = datetime.datetime.now()
        monday = today - datetime.timedelta(days=today.weekday())
        return monday <= date <= monday + datetime.timedelta(days=6)
    except:
        return False

def ensure_activities_structure(class_name):
    """Ensure the activities.json file has the correct structure for a class"""
    activities = load_data(ACTIVITIES_FILE)
    if not isinstance(activities, dict):
        activities = {}
    
    if class_name not in activities:
        activities[class_name] = {}
    
    # Ensure all required sections exist
    for section in ['activities', 'assignments', 'projects', 'reports']:
        if section not in activities[class_name]:
            activities[class_name][section] = [] if section != 'activities' else {}
    
    save_data(ACTIVITIES_FILE, activities)
    return activities

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully!")
    return redirect(url_for("start"))

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("start"))

    user = session["user"]
    role = session["role"]
    classes = load_data(CLASS_FILE)
    users = load_data(USER_FILE)
    attendance = load_data(ATTEND_FILE)
    
    # Initialize dashboard_data dictionary
    dashboard_data = {}
    
    if role == 'teacher':
        # For teachers, show their classes
        teacher_classes = {c: info for c, info in classes.items() if info["teacher"] == user}
        if len(teacher_classes) == 1:
            session['active_class'] = next(iter(teacher_classes.keys()))
        elif len(teacher_classes) == 0:
            session.pop('active_class', None)
    else:
        # For students, show their class
        student_class = users.get(user, {}).get('class_name')
        if student_class and student_class in classes:
            # Create a dictionary with just the student's class
            teacher_classes = {student_class: classes[student_class]}

    # Get active class
    active_class = session.get('active_class') if role == 'teacher' else users.get(user, {}).get('class_name')
    
    # Get attendance stats for the active class
    if active_class:
        attendance_stats = calculate_attendance_stats(active_class)
        dashboard_data.update({
            'total_students': attendance_stats['total_students'],
            'today_attendance': attendance_stats['today_attendance'],
            'weekly_attendance': attendance_stats['weekly_attendance']
        })
    for cname, cinfo in classes.items():
        if role == "teacher" and cinfo["teacher"] != user:
            continue

        # Get students in class
        students = cinfo.get("students", [])
        
        # Calculate today's attendance
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        today_present = 0
        if today in attendance.get(cname, {}):
            today_present = len([s for s in students if attendance[cname][today].get(s, "").lower() == "present"])
        today_percentage = (today_present / len(students)) * 100 if students else 0

        # Calculate weekly average
        week_dates = [(datetime.datetime.now() - datetime.timedelta(days=x)).strftime("%Y-%m-%d") for x in range(7)]
        weekly_present = 0
        total_days = 0
        for date in week_dates:
            if date in attendance.get(cname, {}):
                present = len([s for s in students if attendance[cname][date].get(s, "").lower() == "present"])
                weekly_present += present
                total_days += 1
        weekly_avg = (weekly_present / (total_days * len(students))) * 100 if total_days and students else 0

        # Calculate attendance stats
        stats = calculate_attendance_stats(cname)
        
        # Get next class information
        next_class = get_next_class(cname)
        if next_class["subject"] == "No Class":
            # If no next class today, get tomorrow's first class
            tomorrow = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%A")
            schedules = load_data(SCHEDULE_FILE)
            if cname in schedules and tomorrow in schedules[cname]:
                tomorrow_classes = sorted(schedules[cname][tomorrow], 
                    key=lambda x: datetime.datetime.strptime(x["time"], "%I:%M %p").time())
                if tomorrow_classes:
                    next_class = {
                        "subject": tomorrow_classes[0]["subject"],
                        "time": f"Tomorrow {tomorrow_classes[0]['time']}"
                    }

        dashboard_data[cname] = {
            "students": students,
            "today_attendance": "{:.1f}".format(stats['today_attendance']),
            "weekly_avg": "{:.1f}".format(stats['weekly_attendance']),
            "present_count": stats['today_present'],
            "total_students": stats['total_students'],
            "next_class": next_class
        }

    # Auto-assign students to class if class_name missing by scanning classes
    if role == 'student' and users.get(user) and not users.get(user).get('class_name'):
        for cname, info in classes.items():
            if user in info.get('students', []):
                users[user]['class_name'] = cname
                save_data(USER_FILE, users)
                break

    data = {}
    if role == "teacher":
        # show teacher's classes
        data = {c: info for c, info in classes.items() if info["teacher"] == user}
        today = datetime.date.today().isoformat()
        
        for cname, info in data.items():
            # Initialize stats
            info.setdefault("attendance_percent", {})
            info.setdefault("status", {})
            class_records = attendance.get(cname, {})
            total_days = len(class_records)
            
            # Use the new attendance calculation function
            stats = calculate_attendance_stats(cname)
            info['today_attendance'] = stats['today_attendance']
            info['weekly_avg'] = stats['weekly_attendance']
            info['present_count'] = stats['today_present']
            info['total_students'] = stats['total_students']
                
            # determine latest date for status
            latest_date = None
            if class_records:
                try:
                    latest_date = sorted(class_records.keys())[-1]
                except Exception:
                    latest_date = None
            for s in info.get("students", []):
                # count present days robustly against multiple record shapes
                present_days = 0
                for rec in class_records.values():
                    pres = rec.get('present') if isinstance(rec, dict) else None
                    if isinstance(pres, list):
                        if s in pres:
                            present_days += 1
                    elif isinstance(pres, dict):
                        # mapping student->status
                        if pres.get(s) in ('present', 'Present', 'P', '1', True):
                            present_days += 1
                    elif isinstance(rec, list):
                        # record itself is a list of names
                        if s in rec:
                            present_days += 1
                    else:
                        # fallback: try string membership
                        try:
                            if pres and isinstance(pres, str) and s in pres:
                                present_days += 1
                        except Exception:
                            pass
                info["attendance_percent"][s] = round((present_days / total_days) * 100, 2) if total_days else 0
                if latest_date:
                    info["status"][s] = "Present" if s in class_records.get(latest_date, {}).get("present", []) else "Absent"
                else:
                    info["status"][s] = "N/A"
    else:
        # student view - be defensive if class_name missing
        class_name = users.get(user, {}).get("class_name")
        if not class_name:
                # Student exists but not assigned to a class yet
                data = {}
        else:
            cls = classes.get(class_name, {})
            class_records = attendance.get(class_name, {})
            total_days = len(class_records)
            present_days = 0
            today_records = {}
            latest_date = None

            for date, rec in class_records.items():
                pres = rec.get('present') if isinstance(rec, dict) else None
                is_present = False
                
                if isinstance(pres, list) and user in pres:
                    is_present = True
                elif isinstance(pres, dict) and pres.get(user) in ('present', 'Present', 'P', '1', True):
                    is_present = True
                elif isinstance(rec, list) and user in rec:
                    is_present = True
                elif pres and isinstance(pres, str) and user in pres:
                    is_present = True

                if is_present:
                    present_days += 1

                if date > (latest_date or ""):
                    latest_date = date
                    today_records = rec

            weekly_percent = round((present_days / total_days) * 100, 2) if total_days else 0
            status = "Present" if user in today_records.get("present", []) else "Absent"
            
            data = {
                class_name: {
                    "total_students": 1,
                    "today_attendance": "100.0" if status == "Present" else "0.0",
                    "present_count": 1 if status == "Present" else 0,
                    "weekly_average": weekly_percent,
                    "next_class": cls.get("schedule", {}).get(datetime.datetime.now().strftime("%A"), {"subject": "No Class"})[0] if cls.get("schedule") else {"subject": "No Class"},
                    "attendance_percent": weekly_percent
                }
            }
            
    # Add user_info to session for navigation
    session['user_info'] = users.get(user, {})
    
    return render_template("dashboard_new.html", role=role, username=user, data=data, users=users)

@app.route("/register_auth", methods=["GET", "POST"])
def register_auth():
    """Login page specifically for class registration"""
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_data(USER_FILE)
        
        if username in users and users[username]["role"] == "teacher" and check_password_hash(users[username]["password"], password):
            session["register_auth"] = username  # Special session key for registration
            flash(f"Welcome {username}! You can now register a class.")
            return redirect(url_for("register"))
            
        flash("Invalid teacher credentials")
    return render_template("register_login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    # Check for register authorization
    if "register_auth" not in session:
        flash("Please login with teacher credentials to register a class")
        return redirect(url_for("register_auth"))
    
    # Load users for teacher selection dropdown
    users = load_data(USER_FILE)
    
    if request.method == "POST":
        class_name = request.form.get("class_name")
        teacher_name = request.form.get("teacher_name")
        representative = request.form.get("representative")

        users = load_data(USER_FILE)
        classes = load_data(CLASS_FILE)
        
        # Handle creation of a new teacher if requested
        if teacher_name == "__new__":
            new_tn = (request.form.get("new_teacher_username") or "").strip()
            new_tp = request.form.get("new_teacher_password") or ""
            new_phone = request.form.get("new_teacher_phone") or ""
            if not new_tn:
                flash("Please provide a username for the new teacher.")
                return render_template("register.html", users=users, authorizing_teacher=session.get("register_auth"))
            if new_tn in users:
                flash("That username already exists. Please select from the list instead.")
                return render_template("register.html", users=users, authorizing_teacher=session.get("register_auth"))
            users[new_tn] = {"password": generate_password_hash(new_tp or "teacher"), "role": "teacher", "phone": new_phone}
            teacher_name = new_tn
        else:
            # Validate teacher exists and is actually a teacher
            if not teacher_name or teacher_name not in users or users[teacher_name]["role"] != "teacher":
                flash("Please select a valid teacher!")
                return render_template("register.html", users=users, authorizing_teacher=session.get("register_auth"))

        # read repeated student fields
        usernames = request.form.getlist('student_username')
        passwords = request.form.getlist('student_password')
        phones = request.form.getlist('student_phone')
        rolls = request.form.getlist('student_roll')

        students = []
        for i, uname in enumerate(usernames):
            uname = (uname or '').strip()
            if not uname:
                continue
            pwd = (passwords[i] if i < len(passwords) else '') or 'student'
            phone = phones[i] if i < len(phones) else ''
            roll = rolls[i] if i < len(rolls) else ''
            students.append(uname)
            users[uname] = {"password": generate_password_hash(pwd), "role": "student", "class_name": class_name, "phone": phone, "rollno": roll}

        classes[class_name] = {
            "teacher": teacher_name,
            "authorized_by": session["register_auth"],  # Store who authorized the registration
            "representative": representative or "",
            "students": students
        }

        # persist users and classes
        save_data(USER_FILE, users)
        save_data(CLASS_FILE, classes)

        # ensure attendance and activities containers exist for the new class
        attendance = load_data(ATTEND_FILE)
        if class_name not in attendance:
            attendance[class_name] = {}
            save_data(ATTEND_FILE, attendance)

        # Initialize activities with proper structure
        activities = load_data('activities.json')
        if not isinstance(activities, dict):
            activities = {}
        activities[class_name] = {
            "activities": {},  # date -> note mapping
            "assignments": [],  # list of assignment objects
            "projects": [],    # list of project objects
            "reports": [],     # list of report objects
            "curriculum": []   # list of curriculum items
        }
        save_data('activities.json', activities)

        # Clear the registration authorization
        session.pop("register_auth", None)
        flash(f"Class registered successfully! Assigned to teacher: {teacher_name}")
        return redirect(url_for("dashboard"))

    return render_template("register.html", users=users, authorizing_teacher=session["register_auth"])

@app.route("/class_info/<path:class_name>", methods=["GET", "POST"])
def class_info(class_name):
    from urllib.parse import unquote
    class_name = unquote(class_name)
    if "user" not in session:
        return redirect(url_for("start"))
    
    if session["role"] != "teacher":
        flash("Only teachers can access class information")
        return redirect(url_for("dashboard"))

    classes = load_data(CLASS_FILE)
    info = classes.get(class_name, {})
    
    # Verify this teacher owns this class
    if info.get("teacher") != session["user"]:
        flash("You can only edit your own classes")
        return redirect(url_for("dashboard"))

    users = load_data(USER_FILE)

    if request.method == "POST" and session["role"] == "teacher":
        # representative
        info["representative"] = request.form.get("representative", "")

        # existing students (hidden inputs named students_existing)
        existing = request.form.getlist("students_existing")
        updated_students = []
        for s in existing:
            updated_students.append(s)
            # fields names like passwords[username], phones[username], rolls[username]
            pw = request.form.get(f"passwords[{s}]")
            phone = request.form.get(f"phones[{s}]")
            roll = request.form.get(f"rolls[{s}]")
            if s in users:
                if pw:
                    users[s]["password"] = generate_password_hash(pw)
                if phone is not None:
                    users[s]["phone"] = phone
                if roll is not None:
                    users[s]["rollno"] = roll
            else:
                # create user if somehow missing
                users[s] = {"password": generate_password_hash(pw or "student"), "role": "student", "class_name": class_name}
                if phone:
                    users[s]["phone"] = phone
                if roll:
                    users[s]["rollno"] = roll

        # new students (comma-separated) and a default password field
        new_students = [x.strip() for x in request.form.get("new_students", "").split(",") if x.strip()]
        new_pw = request.form.get("new_student_pw")
        for s in new_students:
            if s in users:
                # update existing user's class
                users[s]["class_name"] = class_name
            else:
                users[s] = {"password": generate_password_hash(new_pw or "student"), "role": "student", "class_name": class_name}
            updated_students.append(s)

        info["students"] = updated_students
        classes[class_name] = info
        save_data(USER_FILE, users)
        save_data(CLASS_FILE, classes)
        flash("Class details updated!")
        return redirect(url_for("dashboard"))

    return render_template("class_info.html", info=info, role=session["role"], class_name=class_name, users=users)

@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    if "user" not in session or session["role"] != "teacher":
        flash("Only teachers can change password.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        users = load_data(USER_FILE)
        old = request.form["old"]
        new = request.form["new"]
        u = session["user"]

        if check_password_hash(users[u]["password"], old):
            users[u]["password"] = generate_password_hash(new)
            save_data(USER_FILE, users)
            flash("Password changed successfully!")
        else:
            flash("Old password incorrect!")

    return render_template("class_info.html", info={}, role="teacher")

@app.route("/attendance/<path:class_name>", methods=["GET", "POST"])
def attendance(class_name):
    from urllib.parse import unquote
    class_name = unquote(class_name)
    if "user" not in session:
        return redirect(url_for("start"))

    # Load necessary data
    classes = load_data(CLASS_FILE)
    users = load_data(USER_FILE)
    attendance = load_data(ATTEND_FILE)
    
    # Verify access to class
    if class_name not in classes:
        flash("Class not found")
        return redirect(url_for("dashboard"))
    
    class_info = classes[class_name]
    current_user = session["user"]
    user_role = session["role"]
    
    # Calculate attendance statistics
    stats = calculate_attendance_stats(class_name)
    class_info.update({
        'today_attendance': "{:.1f}".format(stats['today_attendance']),
        'weekly_attendance': "{:.1f}".format(stats['weekly_attendance']),
        'present_count': stats['today_present'],
        'total_students': stats['total_students']
    })
    
    # Get today's schedule
    schedules = load_data(SCHEDULE_FILE)
    today = datetime.datetime.now().strftime("%A")
    today_schedule = schedules.get(class_name, {}).get(today, [])
    if user_role == "teacher":
        if class_info["teacher"] != current_user:
            flash("You can only view your own classes")
            return redirect(url_for("dashboard"))
    elif user_role == "student":
        if users.get(current_user, {}).get("class_name") != class_name:
            flash("You can only view your own class")
            return redirect(url_for("dashboard"))
        
    # Store active class in session
    session['active_class'] = class_name

    today = datetime.date.today().isoformat()

    if request.method == "POST" and session["role"] == "teacher":
        present = request.form.getlist("present")
        attendance.setdefault(class_name, {})[today] = {"present": present}
        save_data(ATTEND_FILE, attendance)
        flash("Attendance saved!")
        return redirect(url_for("dashboard"))

    # Prepare records with absent lists for template
    raw_records = attendance.get(class_name, {})
    students = class_info.get('students', [])
    records_processed = []
    for date in sorted(raw_records.keys()):
        present = raw_records.get(date, {}).get('present') or []
        absent = [s for s in students if s not in present]
        records_processed.append({"date": date, "present": present, "absent": absent})
    
    today_attendance = raw_records.get(today, {}).get('present', [])

    return render_template("attendance.html", class_name=class_name, info=class_info, users=users, today_attendance=today_attendance, records=records_processed[:7], role=user_role)  # Show last 7 days
    today_present = today_records.get('present', [])
    total_students = len(class_info.get('students', []))
    today_percentage = (len(today_present) * 100 // total_students) if total_students > 0 else 0
    
    # Calculate weekly average
    week_dates = []
    current = datetime.date.today()
    for i in range(7):
        week_dates.append((current - datetime.timedelta(days=i)).isoformat())
    
    week_records = [attendance.get(class_name, {}).get(date, {}).get('present', []) 
                   for date in week_dates 
                   if date in attendance.get(class_name, {})]
    
    weekly_avg = 0
    if week_records:
        week_total = sum(len(present) for present in week_records)
        week_days = len(week_records) * total_students
        weekly_avg = (week_total * 100 // week_days) if week_days > 0 else 0
    
    class_info['today_attendance'] = today_percentage
    class_info['weekly_avg'] = weekly_avg

    return render_template("attendance.html", 
                         role=session["role"], 
                         class_name=class_name,
                         records=records_processed,
                         info=class_info,
                         users=users,
                         today_date=today)


@app.route('/save_attendance', methods=['POST'])
def save_attendance():
    """AJAX endpoint to save attendance from the front-end fetch call.
    Expects form values 'present' (multiple) and uses session['active_class'] as class name.
    Returns JSON with status 200 on success, 400/401 on failure.
    """
    # Basic checks
    if 'user' not in session or session.get('role') != 'teacher':
        app.logger.warning('Unauthorized save_attendance attempt')
        return (jsonify({'status': 'error', 'message': 'Unauthorized'}), 401)

    class_name = session.get('active_class')
    if not class_name:
        app.logger.error('No active_class in session when saving attendance')
        return (jsonify({'status': 'error', 'message': 'No active class selected'}), 400)

    try:
        present = request.form.getlist('present')
        # normalize to list of strings
        present = [str(p) for p in present]

        attendance = load_data(ATTEND_FILE)
        today = datetime.date.today().isoformat()
        attendance.setdefault(class_name, {})[today] = {'present': present}
        save_data(ATTEND_FILE, attendance)
        app.logger.info(f"Saved attendance for {class_name} on {today}: {present}")
        return jsonify({'status': 'success'})
    except Exception as e:
        app.logger.exception('Failed to save attendance via /save_attendance')
        return (jsonify({'status': 'error', 'message': 'Failed to save attendance'}), 500)


@app.route('/activities/<path:class_name>', methods=['GET', 'POST'])
def activities(class_name):
    from urllib.parse import unquote
    class_name = unquote(class_name)
    if 'user' not in session:
        return redirect(url_for('start'))
        
    # Load necessary data
    classes = load_data(CLASS_FILE)
    users = load_data(USER_FILE)
    role = session["role"]
    current_user = session["user"]
    
    # Verify class exists
    if class_name not in classes:
        flash("Class not found")
        return redirect(url_for('dashboard'))
        
    class_info = classes[class_name]
    
    # Check if user has permission to access this class
    if role == "teacher" and class_info["teacher"] != current_user:
        flash("You can only view your own classes")
        return redirect(url_for("dashboard"))
    elif role == "student" and users.get(current_user, {}).get("class_name") != class_name:
        flash("You can only view your own class")
        return redirect(url_for("dashboard"))
        
    # Store active class in session
    session['active_class'] = class_name
        
    class_info = classes[class_name]
    if role == 'teacher' and class_info['teacher'] != session['user']:
        flash("You can only manage activities for your own classes")
        return redirect(url_for('dashboard'))
        
    activities = load_data('activities.json')

    # ensure activities[class_name] exists and has structured sections
    class_acts = activities.setdefault(class_name, {}) if isinstance(activities, dict) else {}
    # initialize sections
    class_acts.setdefault('activities', {})
    class_acts.setdefault('assignments', [])
    class_acts.setdefault('projects', [])
    class_acts.setdefault('reports', [])

    if request.method == 'POST' and role == 'teacher':
        item_type = request.form.get('item_type', 'activity')
        title = request.form.get('title', '').strip()
        date = request.form.get('date')
        note = request.form.get('note', '').strip()
        if item_type == 'activity':
            # store as date->note
            class_acts['activities'][date] = note
        else:
            entry = {"title": title or '(no title)', "note": note, "submissions": []}
            if item_type == 'assignment':
                entry['due'] = date
                class_acts['assignments'].append(entry)
            elif item_type == 'project':
                entry['due'] = date
                class_acts['projects'].append(entry)
            elif item_type == 'report':
                entry['date'] = date
                class_acts['reports'].append(entry)

        activities[class_name] = class_acts
        save_data('activities.json', activities)
        flash('Activity saved')
        return redirect(url_for('activities', class_name=class_name))

    return render_template('activities.html', class_name=class_name, role=role, activities=class_acts)


@app.route("/add_student", methods=["POST"])
def add_student():
    if "user" not in session or session["role"] != "teacher":
        return redirect(url_for("start"))
    
    users = load_data(USER_FILE)
    action = request.form.get("action")
    username = request.form.get("username")
    roll_no = request.form.get("roll_no")
    class_name = request.form.get("class")
    phone = request.form.get("phone")
    password = request.form.get("password")

    if action == "add":
        if username in users:
            flash("Student with this username already exists!")
            return redirect(url_for("students"))
        
        # Add new student
        users[username] = {
            "role": "student",
            "password": generate_password_hash(password),
            "roll_no": roll_no,
            "class": class_name,
            "phone": phone
        }
        
        # Add student to class
        classes = load_data(CLASS_FILE)
        if class_name in classes:
            if "students" not in classes[class_name]:
                classes[class_name]["students"] = []
            if username not in classes[class_name]["students"]:
                classes[class_name]["students"].append(username)
            save_data(CLASS_FILE, classes)
            
    elif action == "edit":
        student_id = request.form.get("student_id")
        if student_id not in users or users[student_id]["role"] != "student":
            flash("Student not found!")
            return redirect(url_for("students"))
            
        # Update student details
        old_class = users[student_id].get("class")
        users[student_id].update({
            "roll_no": roll_no,
            "class": class_name,
            "phone": phone
        })
        
        # Update password if provided
        if password:
            users[student_id]["password"] = generate_password_hash(password)
            
        # Update class assignments if class changed
        if old_class != class_name:
            classes = load_data(CLASS_FILE)
            # Remove from old class
            if old_class in classes and "students" in classes[old_class]:
                if student_id in classes[old_class]["students"]:
                    classes[old_class]["students"].remove(student_id)
            # Add to new class
            if class_name in classes:
                if "students" not in classes[class_name]:
                    classes[class_name]["students"] = []
                if student_id not in classes[class_name]["students"]:
                    classes[class_name]["students"].append(student_id)
            save_data(CLASS_FILE, classes)
    
    save_data(USER_FILE, users)
    flash("Student details saved successfully!")
    return redirect(url_for("students"))

@app.route("/students")
def students():
    if "user" not in session:
        return redirect(url_for("start"))
    
    users = load_data(USER_FILE)
    classes = load_data(CLASS_FILE)
    
    if session["role"] == "teacher":
        # Get only the classes this teacher is responsible for
        teacher_classes = {
            class_name: info 
            for class_name, info in classes.items() 
            if info.get("teacher") == session["user"]
        }
        
        # Get students only from teacher's classes
        students_list = []
        for username, info in users.items():
            if info.get("role") == "student":
                # Check both class_name and class fields
                student_class = info.get("class_name") or info.get("class")
                # Only include student if they belong to one of teacher's classes
                if student_class in teacher_classes:
                    # Create a normalized student record
                    student_record = {
                        "username": username,
                        "role": "student",
                        "roll_no": info.get("rollno") or info.get("roll_no", "N/A"),
                        "class": student_class,
                        "phone": info.get("phone", "N/A")
                    }
                    students_list.append(student_record)
                    
        # Sort students by class and roll number
        students_list.sort(key=lambda x: (x.get("class", ""), x.get("roll_no", "")))
    else:
        # Students can see all classmates in their class
        if session["user"] in users:
            user_info = users[session["user"]]
            student_class = user_info.get("class_name") or user_info.get("class")
            
            if student_class:
                students_list = []
                for username, info in users.items():
                    if info.get("role") == "student":
                        user_class = info.get("class_name") or info.get("class")
                        if user_class == student_class:
                            students_list.append({
                                "username": username,
                                "role": "student",
                                "roll_no": info.get("rollno") or info.get("roll_no", "N/A"),
                                "class": user_class,
                                "phone": info.get("phone", "N/A")
                            })
                # Sort students by roll number
                students_list.sort(key=lambda x: x.get("roll_no", ""))
            else:
                students_list = []
        else:
            students_list = []
    
    return render_template(
        "students.html", 
        students=students_list,
        role=session["role"]
    )

@app.route("/reports")
def reports():
    if "user" not in session:
        return redirect(url_for("start"))
    
    classes = load_data(CLASS_FILE)
    attendance = load_data(ATTEND_FILE)
    users = load_data(USER_FILE)
    current_user = session["user"]
    user_info = users.get(current_user, {})
    user_role = session["role"]
    
    reports_data = {}
    if user_role == "teacher":
        # Get only this teacher's classes
        teacher_classes = {c: info for c, info in classes.items() if info["teacher"] == current_user}
        
        for class_name, info in teacher_classes.items():
            reports_data[class_name] = get_class_report(class_name, info, attendance)
    else:
        # For students, show only their class and personal report
        student_class = user_info.get("class_name")
        if student_class and student_class in classes:
            reports_data[student_class] = get_class_report(
                student_class, 
                classes[student_class], 
                attendance,
                student=current_user
            )
    
    return render_template("reports.html", 
                         reports=reports_data,
                         role=user_role,
                         is_student=(user_role == "student"))

def get_class_report(class_name, info, attendance, student=None):
    class_records = attendance.get(class_name, {})
    total_days = len(class_records)
    
    if total_days > 0:
        students = info.get("students", [])
        monthly_data = {}
        
        if student:
            # Student-specific report
            total_present = 0
            for date, record in class_records.items():
                present = record.get("present", [])
                if student in present:
                    total_present += 1
                
                month = date[:7]  # YYYY-MM format
                monthly_data.setdefault(month, {"present": 0, "total": 0})
                monthly_data[month]["total"] += 1
                if student in present:
                    monthly_data[month]["present"] += 1
                    
            avg_attendance = (total_present * 100) // total_days if total_days else 0
        else:
            # Class-wide report
            total_present = 0
            for record in class_records.values():
                present = record.get("present", [])
                total_present += len(present)
            
            avg_attendance = (total_present * 100) // (total_days * len(students)) if students else 0
            
            # Get monthly breakdown for class
            for date, record in class_records.items():
                month = date[:7]  # YYYY-MM format
                monthly_data.setdefault(month, {"present": 0, "total": 0})
                monthly_data[month]["present"] += len(record.get("present", []))
                monthly_data[month]["total"] += len(students)
        
        return {
            "total_days": total_days,
            "average_attendance": avg_attendance,
            "monthly_data": monthly_data
        }
    return None

@app.route("/settings")
def settings():
    if "user" not in session:
        return redirect(url_for("start"))
    
    users = load_data(USER_FILE)
    user_info = users.get(session["user"], {})
    
    return render_template("settings.html", 
                         user_info=user_info,
                         role=session["role"])


@app.route('/set_active_class', methods=['POST'])
def set_active_class():
    if 'user' not in session:
        return redirect(url_for('start'))
    
    data = request.get_json()
    if data and data.get('class_name'):
        session['active_class'] = data['class_name']
        return jsonify({'status': 'success'})
    return jsonify({'status': 'error', 'message': 'No class name provided'})

@app.route('/activities/<class_name>/submit', methods=['POST'])
def activities_submit(class_name):
    if 'user' not in session:
        return redirect(url_for('start'))
    user = session['user']
    role = session['role']
    if role != 'student':
        flash('Only students can submit items')
        return redirect(url_for('activities', class_name=class_name))

    activities = load_data('activities.json')
    class_acts = activities.get(class_name, {})
    item_type = request.form.get('item_type')
    idx = int(request.form.get('index', -1))

    if not class_acts:
        flash('No such class activities')
        return redirect(url_for('activities', class_name=class_name))

    section = None
    if item_type == 'assignment':
        section = class_acts.get('assignments', [])
    elif item_type == 'project':
        section = class_acts.get('projects', [])
    elif item_type == 'report':
        section = class_acts.get('reports', [])
    else:
        flash('Unsupported item type')
        return redirect(url_for('activities', class_name=class_name))

    if idx < 0 or idx >= len(section):
        flash('Invalid item')
        return redirect(url_for('activities', class_name=class_name))

    entry = section[idx]
    entry.setdefault('submissions', [])
    if user not in entry['submissions']:
        entry['submissions'].append(user)
        activities[class_name] = class_acts
        save_data('activities.json', activities)
        flash('Submission recorded')
    else:
        flash('You already submitted')

    return redirect(url_for('activities', class_name=class_name))

# Curriculum Routes
def is_this_week(date_str):
    try:
        date = datetime.datetime.strptime(date_str, '%Y-%m-%d')
        today = datetime.datetime.now()
        monday = today - datetime.timedelta(days=today.weekday())
        return monday <= date <= monday + datetime.timedelta(days=6)
    except:
        return False

@app.route("/curriculum/<path:class_name>")
def curriculum_overview(class_name):
    if "user" not in session:
        return redirect(url_for("start"))
    
    activities = load_data(ACTIVITIES_FILE)
    class_activities = activities.get(class_name, {})
    
    # Calculate summary statistics
    assignments = class_activities.get('assignments', [])
    projects = class_activities.get('projects', [])
    class_activities_list = class_activities.get('activities', {})
    sports = class_activities.get('sports', [])
    
    stats = {
        'assignments': {
            'total': len(assignments),
            'pending': sum(1 for a in assignments if not a.get('completed', False))
        },
        'projects': {
            'total': len(projects),
            'upcoming': sum(1 for p in projects if not p.get('completed', False))
        },
        'activities': {
            'total': len(class_activities_list),
            'completed': sum(1 for _, a in class_activities_list.items() if a.get('completed', False))
        },
        'sports': {
            'total': len(sports),
            'next_event': next((s['title'] for s in sports if not s.get('completed', False)), 'None')
        }
    }
    
    return render_template("curriculum_activities.html", 
                         class_name=class_name, 
                         activities=class_activities,
                         stats=stats,
                         role=session.get('role'))

@app.route("/curriculum/<path:class_name>/activities", methods=['GET', 'POST'])
def class_activities(class_name):
    if "user" not in session:
        return redirect(url_for("start"))
    
    activities = load_data(ACTIVITIES_FILE)
    if class_name not in activities:
        activities[class_name] = {}
    if 'activities' not in activities[class_name]:
        activities[class_name]['activities'] = {}
    
    # Handle new activity submission
    if request.method == 'POST' and session.get('role') == 'teacher':
        date = request.form.get('activity_date')
        note = request.form.get('activity_note')
        if date and note:
            activities[class_name]['activities'][date] = {
                'note': note,
                'completed': False
            }
            save_data(ACTIVITIES_FILE, activities)
            flash('Activity added successfully!', 'success')
    
    # Get activities and sort by date
    activity_list = activities[class_name].get('activities', {})
    activity_items = [
        {'date': date, 'note': details['note'] if isinstance(details, dict) else details}
        for date, details in activity_list.items()
    ]
    activity_items.sort(key=lambda x: x['date'], reverse=True)
    
    stats = {
        'total': len(activity_items),
        'this_week': sum(1 for a in activity_items if is_this_week(a['date'])),
        'completed': sum(1 for a in activity_items if isinstance(activity_list[a['date']], dict) and activity_list[a['date']].get('completed', False))
    }
    
    return render_template(
        "curriculum_activities.html",
        class_name=class_name,
        activities=activity_items,
        stats=stats,
        role=session.get('role')
    )

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)
