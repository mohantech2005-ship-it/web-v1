from flask import render_template, redirect, url_for, session, request, flash
from datetime import datetime, timedelta
import os
from app import app, load_data, save_data

def is_this_week(date_str):
    try:
        date = datetime.strptime(date_str, '%Y-%m-%d')
        today = datetime.now()
        monday = today - timedelta(days=today.weekday())
        return monday <= date <= monday + timedelta(days=6)
    except:
        return False

@app.route("/curriculum/<path:class_name>")
def curriculum_overview(class_name):
    if "user" not in session:
        return redirect(url_for("start"))
    
    activities = load_data('activities.json')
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
    
    activities = load_data('activities.json')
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
            save_data('activities.json', activities)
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
        stats=stats
    )
    try:
        date = datetime.datetime.strptime(date_str, '%Y-%m-%d')
        today = datetime.datetime.now()
        monday = today - datetime.timedelta(days=today.weekday())
        return monday <= date <= monday + datetime.timedelta(days=6)
    except:
        return False