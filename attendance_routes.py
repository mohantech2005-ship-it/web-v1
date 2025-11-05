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

@app.route("/api/save_attendance", methods=["POST"])
def api_save_attendance():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
        
    users = load_data(USER_FILE)
    user = session["user"]
    role = users[user]["role"]
    
    if role != "teacher":
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    class_name = data.get("class_name")
    present_students = data.get("present_students", [])
    
    attendance = load_data(ATTEND_FILE)
    if class_name not in attendance:
        attendance[class_name] = {}
        
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    current_time = datetime.datetime.now().strftime("%I:%M %p")
    
    if today not in attendance[class_name]:
        attendance[class_name][today] = {}
        
    classes = load_data(CLASS_FILE)
    for student in classes[class_name]["students"]:
        attendance[class_name][today][student] = {
            "status": "present" if student in present_students else "absent",
            "marked_by": session["user"],
            "time": current_time
        }
    
    save_data(ATTEND_FILE, attendance)
    return jsonify({"message": "Attendance saved successfully"})

@app.route("/api/attendance/history/<class_name>")
def api_attendance_history(class_name):
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    history = get_attendance_history(class_name, start_date, end_date)
    
    return jsonify({"history": history})