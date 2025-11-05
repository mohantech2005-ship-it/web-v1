import json
from pathlib import Path

root = Path(__file__).parent
users_file = root / 'users.json'
class_file = root / 'class.json'

users = json.loads(users_file.read_text())
classes = json.loads(class_file.read_text())

updated = False
for cname, info in classes.items():
    for s in info.get('students', []):
        if s in users and not users[s].get('class_name'):
            users[s]['class_name'] = cname
            updated = True
            print(f"Assigned {s} -> {cname}")

if updated:
    backup = root / 'users.json.bak'
    backup.write_text(json.dumps(json.loads(users_file.read_text()), indent=2))
    users_file.write_text(json.dumps(users, indent=2))
    print('users.json updated, backup created at users.json.bak')
else:
    print('No changes needed')
