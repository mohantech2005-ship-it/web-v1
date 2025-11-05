from app import app
import traceback

try:
    tmpl = app.jinja_env.get_template('dashboard.html')
    print('Template compiled OK')
except Exception:
    traceback.print_exc()
