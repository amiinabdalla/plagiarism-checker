import hmac
import re
import secrets
from datetime import timedelta
from flask import (g, session, request, redirect, url_for, render_template, abort, Response)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from psycopg2.errors import UniqueViolation

# One dummy hash avoids a fast password check for nonexistent accounts.
DUMMY = generate_password_hash(secrets.token_hex(32), method='scrypt:32768:8:1')

def setup(app, db):
    @app.before_request
    def security():
        g.user = None
        if session.get('uid'):
            with db() as con, con.cursor() as cur:
                cur.execute('SELECT id, full_name, email, role FROM public.users WHERE id=%s AND active', (session['uid'],))
                row = cur.fetchone()
            if row:
                g.user = dict(zip(('id','name','email','role'), row))
            else:
                session.clear()
        if request.method == 'POST':
            token = session.get('csrf','')
            supplied = request.form.get('csrf_token','')
            if not token or not hmac.compare_digest(token.encode(), supplied.encode()):
                abort(400, 'Invalid or expired form. Reload the page.')

    @app.context_processor
    def context():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        return {'csrf_token': session['csrf'], 'current_user': g.get('user')}

    @app.after_request
    def headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    def login_required(fn):
        @wraps(fn)
        def guarded(*a, **kw):
            if not g.user:
                return redirect(url_for('login'))
            return fn(*a, **kw)
        return guarded

    def admin_required(fn):
        @wraps(fn)
        @login_required
        def guarded(*a, **kw):
            if g.user['role'] != 'admin':
                abort(403)
            return fn(*a, **kw)
        return guarded

    @app.route('/register', methods=['GET','POST'])
    def register():
        if g.user: return redirect(url_for('dashboard'))
        error = None
        if request.method == 'POST':
            name = request.form.get('name','').strip()
            email = request.form.get('email','').strip().lower()
            pw = request.form.get('password','')
            if not 2 <= len(name) <= 100 or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
                error = 'Enter a valid name and email.'
            elif not 10 <= len(pw) <= 128 or pw != request.form.get('confirm',''):
                error = 'Passwords must match and contain 10–128 characters.'
            else:
                try:
                    hashed = generate_password_hash(pw, method='scrypt:32768:8:1')
                    with db() as con, con.cursor() as cur:
                        cur.execute("INSERT INTO public.users(full_name,email,password_hash,role) VALUES (%s,%s,%s,'student')",(name,email,hashed))
                    return redirect(url_for('login', registered=1))
                except UniqueViolation:
                    error = 'Unable to register with this email. Try signing in.'
        return render_template('account.html', register=True, error=error)

    @app.route('/login', methods=['GET','POST'])
    def login():
        if g.user: return redirect(url_for('dashboard'))
        error = None
        if request.method == 'POST':
            email = request.form.get('email','').strip().lower()[:254]
            pw = request.form.get('password','')
            if len(pw)>128: pw = ''
            with db() as con, con.cursor() as cur:
                cur.execute('SELECT id,password_hash,active,locked_until > now() FROM public.users WHERE email=%s FOR UPDATE',(email,))
                row = cur.fetchone()
                ok = check_password_hash(row[1] if row else DUMMY, pw)
                if row and row[2] and not row[3] and ok:
                    cur.execute('UPDATE public.users SET failed_attempts=0,locked_until=NULL WHERE id=%s',(row[0],))
                    uid = row[0]
                else:
                    uid = None
                    if row and row[2] and not row[3]:
                        cur.execute("UPDATE public.users SET failed_attempts=CASE WHEN locked_until IS NOT NULL THEN 1 ELSE failed_attempts+1 END, locked_until=CASE WHEN locked_until IS NULL AND failed_attempts>=4 THEN now()+interval '15 minutes' ELSE NULL END WHERE id=%s",(row[0],))
            if uid:
                session.clear(); session['uid']=uid; session.permanent=True
                return redirect(url_for('dashboard'))
            error = 'Invalid credentials or account temporarily unavailable.'
        return render_template('account.html', register=False, error=error)

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.get('/dashboard')
    @login_required
    def dashboard():
        if g.user['role']=='admin': return redirect(url_for('admin_dashboard'))
        with db() as con, con.cursor() as cur:
            cur.execute('SELECT count(*) FROM public.documents WHERE user_id=%s',(g.user['id'],)); docs=cur.fetchone()[0]
            cur.execute('SELECT count(*) FROM public.scan_history WHERE user_id=%s',(g.user['id'],)); scans=cur.fetchone()[0]
            cur.execute('SELECT id,scan_type,title_a,title_b,similarity_score,created_at FROM public.scan_history WHERE user_id=%s ORDER BY id DESC LIMIT 100',(g.user['id'],)); history=cur.fetchall()
        return render_template('dashboard.html', docs=docs, scans=scans, history=history)

    @app.get('/history/<int:scan_id>/report')
    @login_required
    def history_report(scan_id):
        with db() as con, con.cursor() as cur:
            cur.execute('SELECT scan_type,title_a,title_b,similarity_score,assessment,jaccard,overlap,pages_checked,created_at FROM public.scan_history WHERE id=%s AND user_id=%s',(scan_id,g.user['id'])); row=cur.fetchone()
        if not row: abort(404)
        labels=('Mode','Document A','Document B','Similarity (%)','Assessment','Jaccard (%)','Overlap (%)','Web pages checked','Date')
        body='DOCUMENT PLAGIARISM CHECKER — SUMMARY REPORT\n'+'\n'.join(f'{k}: {v}' for k,v in zip(labels,row) if v is not None)+'\nSimilarity alone does not establish plagiarism.\n'
        return Response(body, mimetype='text/plain',headers={'Content-Disposition':f'attachment; filename="scan-{scan_id}.txt"'})

    @app.get('/admin')
    @admin_required
    def admin_dashboard():
        with db() as con, con.cursor() as cur:
            cur.execute('SELECT count(*) FROM public.users'); users=cur.fetchone()[0]
            cur.execute('SELECT count(*) FROM public.documents'); docs=cur.fetchone()[0]
            cur.execute('SELECT count(*) FROM public.scan_history'); scans=cur.fetchone()[0]
            cur.execute('SELECT id,full_name,email,role,active FROM public.users ORDER BY id DESC LIMIT 100'); accounts=cur.fetchall()
            cur.execute('SELECT id,title,created,user_id FROM public.documents ORDER BY id DESC LIMIT 100'); documents=cur.fetchall()
        return render_template('admin.html',users=users,docs=docs,scans=scans,accounts=accounts,documents=documents)

    @app.post('/admin/users/<int:uid>/toggle')
    @admin_required
    def toggle_user(uid):
        with db() as con, con.cursor() as cur:
            cur.execute("UPDATE public.users SET active=NOT active WHERE id=%s AND role='student'",(uid,))
        return redirect(url_for('admin_dashboard'))

    @app.post('/admin/documents/<int:doc_id>/delete')
    @admin_required
    def delete_document(doc_id):
        with db() as con, con.cursor() as cur:
            cur.execute('DELETE FROM public.documents WHERE id=%s',(doc_id,))
        return redirect(url_for('admin_dashboard'))
    return login_required
