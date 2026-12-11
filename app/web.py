import csv,io,hashlib,hmac,json
from collections import defaultdict
from flask import Blueprint,render_template,request,g,redirect,flash,abort,current_app,Response
from werkzeug.security import generate_password_hash
from . import db,services,auth
from .core import *
from .catalog import CATALOG,validate,choices,ensure_links,archive_guard
bp=Blueprint('web',__name__)

def fingerprint(row):
    return hmac.new(current_app.secret_key.encode(),json.dumps(row,sort_keys=True,default=str).encode(),hashlib.sha256).hexdigest()

def debt_filter():
    clause,params=services.scope(g.user)
    clause=' WHERE 1=1'+clause
    q=text(request.args.get('q'),'Іздеу',100,True)
    if q:
        clause+=' AND (s.full_name LIKE ? OR s.student_number LIKE ? OR sub.name LIKE ?)'
        params += ['%'+q+'%']*3
    for key,column in [('group_id','c.group_id'),('subject_id','c.subject_id')]:
        if request.args.get(key):clause+=' AND '+column+'=?';params.append(ident(request.args[key]))
    state=request.args.get('status')
    if state:
        if state not in ('open','scheduled','resolved','cancelled'):raise ValidationError('Күй сүзгісі қате.')
        clause+=' AND d.status=?';params.append(state)
    if request.args.get('overdue')=='1':clause+=" AND d.status IN ('open','scheduled') AND d.deadline<?";params.append(today())
    for key,op in [('from','>='),('to','<=')]:
        if request.args.get(key):clause+=' AND d.deadline'+op+'?';params.append(day(request.args[key]))
    return clause,params

def courses(cn):
    sql=services.COURSE_SQL+' WHERE c.is_active=1'
    params=[]
    if g.user['role']=='teacher':sql+=' AND c.teacher_id=?';params.append(g.user['teacher_id'])
    return db.rows(cn,sql+' ORDER BY sub.name',params)

def stats(rows):
    return dict(total=len(rows),open=sum(r['status']=='open' for r in rows),scheduled=sum(r['status']=='scheduled' for r in rows),
      resolved=sum(r['status']=='resolved' for r in rows),overdue=sum(r['status'] in ('open','scheduled') and r['deadline']<today() for r in rows),
      students=len({r['student_id'] for r in rows if r['status'] in ('open','scheduled')}))

@bp.get('/')
def home():
    if not g.user:return render_template('landing.html',title='Академиялық қарыздарды басқару')
    scope,params=services.scope(g.user)
    with db.transaction() as cn:
        rows=db.rows(cn,services.DEBT_SQL+' WHERE 1=1'+scope+' ORDER BY d.deadline,d.id',params)
        pending=db.one(cn,"SELECT COUNT(*) n FROM dbo.Students WHERE status='pending' AND is_active=1")['n'] if staff() else 0
        student=db.one(cn,'SELECT s.*,gr.name group_name FROM dbo.Students s LEFT JOIN dbo.StudentGroups gr ON gr.id=s.group_id WHERE s.id=?',(g.user['student_id'],)) if g.user['role']=='student' else None
        session_sql=services.SESSION_SQL+" WHERE rs.status='open' AND rs.starts_at>=SYSUTCDATETIME()"
        if g.user['role']=='teacher':session_sql+=' AND c.teacher_id=?';sp=[g.user['teacher_id']]
        elif g.user['role']=='student':session_sql+=' AND EXISTS(SELECT 1 FROM dbo.Enrollments e WHERE e.course_id=c.id AND e.student_id=?)';sp=[g.user['student_id']]
        else:sp=[]
        upcoming=db.rows(cn,session_sql+' ORDER BY rs.starts_at',sp)[:4]
    return render_template('dashboard.html',title='Басты бет',stats=stats(rows),items=rows[:6],pending=pending,student=student,upcoming=upcoming)

@bp.get('/catalog/<key>')
@roles('admin','coordinator')
def catalog_list(key):
    if key not in CATALOG:abort(404)
    meta=CATALOG[key];where=' WHERE is_active=?';params=[0 if request.args.get('archive')=='1' else 1]
    q=text(request.args.get('q'),'Іздеу',100,True)
    fields=[f[0] for f in meta['fields'] if f[2] in ('text','email','optional')]
    if q and fields:
        where+=' AND ('+' OR '.join('['+f+'] LIKE ?' for f in fields)+')';params+=['%'+q+'%']*len(fields)
    page=number(request.args.get('page',1),'Бет',1,100000,True)
    sort=request.args.get('sort','id')
    if sort not in ['id']+[f[0] for f in meta['fields']]:sort='id'
    with db.transaction() as cn:
        total=db.one(cn,f"SELECT COUNT(*) n FROM dbo.{meta['table']}"+where,params)['n']
        rows=db.rows(cn,f"SELECT * FROM dbo.{meta['table']}"+where+f' ORDER BY [{sort}] OFFSET ? ROWS FETCH NEXT 25 ROWS ONLY',params+[(page-1)*25])
        opts=choices(cn)
    return render_template('catalog.html',title=meta['title'],key=key,meta=meta,items=rows,options=opts,page=page,total=total)

@bp.route('/catalog/<key>/new',methods=['GET','POST'])
@bp.route('/catalog/<key>/<int:id>/edit',methods=['GET','POST'])
@roles('admin','coordinator')
def catalog_edit(key,id=None):
    if key not in CATALOG:abort(404)
    meta=CATALOG[key]
    with db.transaction() as cn:
        item=db.one(cn,f"SELECT * FROM dbo.{meta['table']} WHERE id=?",(id,)) if id else {}
        if id and not item:abort(404)
        opts=choices(cn);token=fingerprint(item)
    if request.method=='POST':
        try:
            data=validate(key,request.form)
            with db.transaction(True) as cn:
                ensure_links(cn,key,data)
                if id:
                    old=db.one(cn,f"SELECT * FROM dbo.{meta['table']} WHERE id=?",(id,))
                    if not hmac.compare_digest(fingerprint(old),request.form.get('fingerprint','')):raise ValidationError('Жазба өзгерген. Бетті жаңартып, қайта өңдеңіз.')
                    if key=='students' and data['group_id']!=old['group_id'] and db.one(cn,'SELECT TOP 1 id FROM dbo.Enrollments WHERE student_id=?',(id,)):
                        raise ValidationError('Оқу нәтижелері бар студенттің тобын бұл формада өзгертуге болмайды.')
                    db.update(cn,meta['table'],id,data)
                else:id=db.insert(cn,meta['table'],data)
                db.audit(cn,g.user['id'],'save',meta['table'],id)
            flash('Деректер SQL Server-де сақталды.','success');return redirect('/catalog/'+key)
        except ValidationError as e:flash(str(e),'error')
        item=request.form.to_dict()
    return render_template('catalog_form.html',title=meta['title']+' · '+('Өзгерту' if id else 'Қосу'),key=key,meta=meta,item=item,options=opts,fingerprint=token)

@bp.post('/catalog/<key>/<int:id>/archive')
@roles('admin','coordinator')
def catalog_archive(key,id):
    if key not in CATALOG:abort(404)
    with db.transaction(True) as cn:
        item=db.one(cn,f"SELECT * FROM dbo.{CATALOG[key]['table']} WHERE id=?",(id,))
        if not item:abort(404)
        if item['is_active']:archive_guard(cn,key,id)
        db.update(cn,CATALOG[key]['table'],id,dict(is_active=not item['is_active']))
        db.audit(cn,g.user['id'],'archive' if item['is_active'] else 'restore',CATALOG[key]['table'],id)
    flash('Жазбаның мұрағат күйі өзгертілді.','success');return redirect('/catalog/'+key)

@bp.get('/assessments')
@roles('admin','coordinator','teacher')
def assessments():
    with db.transaction() as cn:
        options=courses(cn);rows=[];selected=None
        if request.args.get('course_id'):
            selected=services.course(cn,request.args['course_id'],g.user)
            rows=db.rows(cn,"""SELECT s.*,e.id enrollment_id,e.assessment_status,e.initial_score,e.version,e.pass_score
             FROM dbo.Students s LEFT JOIN dbo.Enrollments e ON e.student_id=s.id AND e.course_id=?
             WHERE s.group_id=? AND s.status='active' AND s.is_active=1 ORDER BY s.full_name""",(selected['id'],selected['group_id']))
    return render_template('assessments.html',title='Бағалар ведомосы',courses=options,selected=selected,items=rows)

@bp.post('/assessments')
@roles('admin','coordinator','teacher')
def assessment_save():
    with db.transaction(True) as cn:services.assess(cn,request.form,g.user)
    flash('Баға сақталды. Академиялық қарыз автоматты тексерілді.','success')
    return redirect('/assessments?course_id='+str(ident(request.form.get('course_id'))))

@bp.get('/debts')
def debts():
    where,params=debt_filter()
    page=number(request.args.get('page',1),'Бет',1,100000,True)
    sorts={'deadline':'d.deadline,d.id','student':'s.full_name,d.id','newest':'d.id DESC'}
    with db.transaction() as cn:
        total=db.one(cn,'SELECT COUNT(*) n FROM ('+services.DEBT_SQL+where+') x',params)['n']
        rows=db.rows(cn,services.DEBT_SQL+where+' ORDER BY '+sorts.get(request.args.get('sort'),'d.deadline,d.id')+' OFFSET ? ROWS FETCH NEXT 25 ROWS ONLY',params+[(page-1)*25])
        opts=choices(cn) if staff() else {}
    return render_template('debts.html',title='Менің қарыздарым' if g.user['role']=='student' else 'Академиялық қарыздар',items=rows,options=opts,page=page,total=total)

@bp.get('/notifications')
def notifications():
    scope,params=services.scope(g.user)
    with db.transaction() as cn:
        sql=services.DEBT_SQL.replace('SELECT d.*','SELECT booking.session_id,booking.starts_at,booking.room,d.*')
        sql+=""" OUTER APPLY (SELECT TOP 1 b.session_id,rs.starts_at,rs.room
            FROM dbo.RetakeBookings b JOIN dbo.RetakeSessions rs ON rs.id=b.session_id
            WHERE b.debt_id=d.id AND b.status='scheduled' ORDER BY rs.starts_at) booking"""
        items=db.rows(cn,sql+" WHERE d.status IN ('open','scheduled')"+scope+' ORDER BY d.deadline,d.id',params)
    return render_template('notifications.html',title='Хабарламалар',items=items)

@bp.get('/debts/<int:id>')
def debt_detail(id):
    with db.transaction() as cn:
        item=services.debt(cn,id,g.user)
        history=db.rows(cn,'SELECT event,created_at FROM dbo.DebtEvents WHERE debt_id=? ORDER BY id DESC',(id,))
        bookings=db.rows(cn,"""SELECT b.*,s.starts_at,s.room FROM dbo.RetakeBookings b
            JOIN dbo.RetakeSessions s ON s.id=b.session_id WHERE debt_id=? ORDER BY b.id DESC""",(id,))
        available=db.rows(cn,services.SESSION_SQL+" WHERE rs.course_id=? AND rs.status='open'"+(" AND rs.starts_at>SYSUTCDATETIME()" if g.user['role']=='student' else '')+' ORDER BY rs.starts_at',(item['course_id'],))
    return render_template('debt_detail.html',title=f'Қарыз №{id:04d}',item=item,history=history,bookings=bookings,available=available)

@bp.post('/debts/<int:id>/book')
def booking(id):
    with db.transaction(True) as cn:services.book(cn,id,request.form.get('session_id'),g.user)
    flash('Қайта тапсыруға жазылды.','success');return redirect(f'/debts/{id}')

@bp.post('/debts/<int:id>/cancel')
@roles('admin','coordinator')
def debt_cancel(id):
    with db.transaction(True) as cn:services.cancel_debt(cn,id,request.form.get('reason'),g.user)
    flash('Қарыз тоқтатылды. Себебі тарихта сақталды.','success');return redirect(f'/debts/{id}')

@bp.get('/sessions')
def sessions():
    sql=services.SESSION_SQL+' WHERE 1=1';params=[]
    if g.user['role']=='teacher':sql+=' AND c.teacher_id=?';params.append(g.user['teacher_id'])
    if g.user['role']=='student':
        sql+=' AND EXISTS(SELECT 1 FROM dbo.Enrollments e WHERE e.course_id=c.id AND e.student_id=?)';params.append(g.user['student_id'])
    if request.args.get('from'):sql+=' AND CAST(DATEADD(hour,5,rs.starts_at) AS date)>=?';params.append(day(request.args['from']))
    if request.args.get('to'):sql+=' AND CAST(DATEADD(hour,5,rs.starts_at) AS date)<=?';params.append(day(request.args['to']))
    if request.args.get('status') in ('open','closed','cancelled'):sql+=' AND rs.status=?';params.append(request.args['status'])
    with db.transaction() as cn:items=db.rows(cn,sql+' ORDER BY rs.starts_at DESC',params)
    return render_template('sessions.html',title='Қайта тапсыру кестесі',items=items)

@bp.get('/timetable')
def timetable():
    sql="""SELECT cs.id,cs.weekday,CONVERT(varchar(5),cs.starts_at,108) start_time,
        CONVERT(varchar(5),cs.ends_at,108) end_time,cs.room,cs.class_type,cs.stream_code,
        sub.name subject_name,grp.name group_name,t.full_name teacher_name,c.semester,c.is_demo,
        d.id debt_id,d.status debt_status
        FROM dbo.ClassSchedules cs JOIN dbo.Courses c ON c.id=cs.course_id
        JOIN dbo.Subjects sub ON sub.id=c.subject_id
        JOIN dbo.StudentGroups grp ON grp.id=c.group_id
        JOIN dbo.Teachers t ON t.id=COALESCE(cs.teacher_id,c.teacher_id)
        LEFT JOIN dbo.Enrollments e ON e.course_id=c.id AND e.student_id=?
        LEFT JOIN dbo.Debts d ON d.enrollment_id=e.id
        WHERE cs.is_active=1 AND c.is_active=1"""
    params=[g.user['student_id'] if g.user['role']=='student' else 0]
    if g.user['role']=='teacher':
        sql+=' AND t.id=?';params.append(g.user['teacher_id'])
    elif g.user['role']=='student':
        sql+=' AND grp.id=(SELECT group_id FROM dbo.Students WHERE id=?)';params.append(g.user['student_id'])
    q=text(request.args.get('q'),'Іздеу',100,True)
    if q:
        sql+=' AND (sub.name LIKE ? OR cs.stream_code LIKE ? OR t.full_name LIKE ? OR grp.name LIKE ?)'
        params+=['%'+q+'%']*4
    if request.args.get('day'):
        sql+=' AND cs.weekday=?';params.append(number(request.args['day'],'Апта күні',1,7,True))
    with db.transaction() as cn:
        items=db.rows(cn,sql+' ORDER BY cs.weekday,cs.starts_at,sub.name',params)
        retakes=[]
        if g.user['role']=='student':
            retakes=db.rows(cn,services.SESSION_SQL+""" WHERE rs.status='open' AND EXISTS(
                SELECT 1 FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id
                JOIN dbo.Enrollments e ON e.id=d.enrollment_id
                WHERE b.session_id=rs.id AND b.status='scheduled' AND e.student_id=?)
                ORDER BY rs.starts_at""",(g.user['student_id'],))
    weekdays=['Дүйсенбі','Сейсенбі','Сәрсенбі','Бейсенбі','Жұма','Сенбі','Жексенбі']
    types={'L':'Дәріс','P':'Практикалық сабақ','SRSP':'Оқытушымен өзіндік жұмыс'}
    days=[{'name':name,'items':[dict(row,kind=types[row['class_type']]) for row in items if row['weekday']==index]}
          for index,name in enumerate(weekdays,1) if any(row['weekday']==index for row in items)]
    return render_template('timetable.html',title='Апталық сабақ кестесі',days=days,retakes=retakes,weekdays=weekdays,class_count=len(items))

@bp.route('/sessions/new',methods=['GET','POST'])
@bp.route('/sessions/<int:id>/edit',methods=['GET','POST'])
@roles('admin','coordinator','teacher')
def session_edit(id=None):
    with db.transaction() as cn:
        opts=courses(cn);item=db.one(cn,'SELECT * FROM dbo.RetakeSessions WHERE id=?',(id,)) if id else {}
        if id:
            if not item:abort(404)
            services.course(cn,item['course_id'],g.user)
            item['duration']=int((item['ends_at']-item['starts_at']).total_seconds()/60)
            item['starts_at']=item['starts_at'].replace(tzinfo=timezone.utc).astimezone(TZ).strftime('%Y-%m-%dT%H:%M')
    if request.method=='POST':
        try:
            with db.transaction(True) as cn:id=services.plan(cn,request.form,g.user,id)
            flash('Қайта тапсыру кестесі сақталды.','success');return redirect(f'/sessions/{id}')
        except ValidationError as e:flash(str(e),'error')
        item=request.form.to_dict()
    return render_template('session_form.html',title='Қайта тапсыруды жоспарлау',item=item,courses=opts)

@bp.get('/sessions/<int:id>')
def session_detail(id):
    with db.transaction() as cn:
        item=db.one(cn,services.SESSION_SQL+' WHERE rs.id=?',(id,))
        if not item:abort(404)
        if g.user['role']=='student':
            if not db.one(cn,'SELECT id FROM dbo.Enrollments WHERE course_id=? AND student_id=?',(item['course_id'],g.user['student_id'])):abort(404)
            params=[id,g.user['student_id']];extra=' AND e.student_id=?'
        else:services.course(cn,item['course_id'],g.user);params=[id];extra=''
        bookings=db.rows(cn,"""SELECT b.*,st.full_name student_name,st.student_number,e.pass_score,d.status debt_status
        FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id JOIN dbo.Enrollments e ON e.id=d.enrollment_id
        JOIN dbo.Students st ON st.id=e.student_id WHERE b.session_id=?"""+extra+' ORDER BY st.full_name',params)
    return render_template('session_detail.html',title=f'Қайта тапсыру №{id:04d}',item=item,bookings=bookings,now=now())

@bp.post('/sessions/<int:id>/cancel')
@roles('admin','coordinator','teacher')
def session_cancel(id):
    with db.transaction(True) as cn:services.cancel_session(cn,id,g.user)
    flash('Кесте тоқтатылды. Аяқталмаған қарыздар қайта ашылды.','success');return redirect(f'/sessions/{id}')

@bp.post('/bookings/<int:id>/grade')
@roles('admin','coordinator','teacher')
def grade(id):
    with db.transaction(True) as cn:did=services.grade(cn,id,request.form,g.user)
    flash('Нәтиже сақталды және қарыз күйі жаңартылды.','success');return redirect(f'/debts/{did}')

@bp.get('/reports')
@roles('admin','coordinator','teacher')
def reports():
    where,params=debt_filter()
    with db.transaction() as cn:
        rows=db.rows(cn,services.DEBT_SQL+where+' ORDER BY d.deadline',params)
        resultrows=db.rows(cn,'SELECT b.status,COUNT(*) n FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id JOIN dbo.Enrollments e ON e.id=d.enrollment_id JOIN dbo.Students s ON s.id=e.student_id JOIN dbo.Courses c ON c.id=e.course_id JOIN dbo.Subjects sub ON sub.id=c.subject_id'+where+' GROUP BY b.status',params)
        opts=choices(cn)
    def grouped(field):
        groups={}
        for row in rows:
            key=(row['teacher_id'] if field=='teacher_name' else row['group_name'] if field=='group_name' else row['subject_name'])
            entry=groups.setdefault(key,dict(name=row[field],total=0,active=0,resolved=0))
            entry['total']+=1;entry['active']+=row['status'] in ('open','scheduled');entry['resolved']+=row['status']=='resolved'
        return sorted(groups.values(),key=lambda x:(-x['active'],x['name']))
    return render_template('reports.html',title='Есептер және талдау',stats=stats(rows),options=opts,
       groups=grouped('group_name'),subjects=grouped('subject_name'),teachers=grouped('teacher_name'),
       overdue=[r for r in rows if r['status'] in ('open','scheduled') and r['deadline']<today()],results=resultrows)

@bp.get('/export/debts.csv')
def export():
    where,params=debt_filter()
    with db.transaction() as cn:rows=db.rows(cn,services.DEBT_SQL+where+' ORDER BY d.id',params)
    output=io.StringIO(newline='');writer=csv.writer(output,delimiter=';')
    writer.writerow(['№','Студент','Топ','Пән','Өту балы','Мерзімі','Күйі'])
    def safe(v):
        v=str(v);return "'"+v if v.lstrip().startswith(('=','+','-','@')) else v
    for r in rows:writer.writerow([safe(v) for v in [r['id'],r['student_name'],r['group_name'],r['subject_name'],r['pass_score'],r['deadline'],LABELS[r['status']]]])
    return Response('\ufeff'+output.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=academicarm-report.csv'})

@bp.get('/debts/<int:id>/print')
def print_debt(id):
    with db.transaction() as cn:
        item=services.debt(cn,id,g.user)
        history=db.rows(cn,'SELECT event,created_at FROM dbo.DebtEvents WHERE debt_id=? ORDER BY id',(id,))
    return render_template('print.html',title='Қарыз туралы анықтама',item=item,history=history)

@bp.get('/admin/users')
@roles('admin')
def users():
    q=text(request.args.get('q'),'Іздеу',100,True)
    clause=' WHERE 1=1';params=[]
    if q:
        clause+=' AND (u.full_name LIKE ? OR u.email LIKE ?)';params+=['%'+q+'%','%'+q+'%']
    role=request.args.get('role')
    if role:
        clause+=' AND r.code=?';params.append(role)
    status=request.args.get('status')
    if status in ('active','blocked'):
        clause+=" AND u.approval_status='approved' AND u.is_active=?";params.append(status=='active')
    elif status in ('pending','rejected'):
        clause+=' AND u.approval_status=?';params.append(status)
    sort=request.args.get('sort','newest')
    order='u.id DESC' if sort=='newest' else 'u.full_name ASC' if sort=='name' else 'r.name ASC,u.id DESC'
    with db.transaction() as cn:
        items=db.rows(cn,'SELECT u.id,u.email,u.full_name,u.is_active,u.approval_status,u.approval_note,r.code role_code,r.name role_name FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id'+clause+' ORDER BY '+order,params)
    return render_template('users.html',title='Пайдаланушылар',items=items)

@bp.route('/admin/users/new',methods=['GET','POST'])
@roles('admin')
def user_new():
    with db.transaction() as cn:
        roles_list=db.rows(cn,'SELECT * FROM dbo.Roles ORDER BY id')
        students=db.rows(cn,'SELECT id,full_name name FROM dbo.Students WHERE is_active=1 AND id NOT IN(SELECT student_id FROM dbo.Users WHERE student_id IS NOT NULL)')
        teachers=db.rows(cn,'SELECT id,full_name name FROM dbo.Teachers WHERE is_active=1 AND id NOT IN(SELECT teacher_id FROM dbo.Users WHERE teacher_id IS NOT NULL)')
    if request.method=='POST':
        address=email(request.form.get('email'));name=text(request.form.get('full_name'),'Аты-жөні',150)
        pw=auth.password(request.form.get('password',''),request.form.get('confirm',''))
        role_code=request.form.get('role')
        if role_code not in ('admin','coordinator','teacher','student'):raise ValidationError('Рөл қате.')
        with db.transaction(True) as cn:
            sid=ident(request.form.get('student_id')) if role_code=='student' else None
            tid=ident(request.form.get('teacher_id')) if role_code=='teacher' else None
            if sid and not db.one(cn,'SELECT id FROM dbo.Students WHERE id=? AND is_active=1',(sid,)):raise ValidationError('Студент табылмады.')
            if tid and not db.one(cn,'SELECT id FROM dbo.Teachers WHERE id=? AND is_active=1',(tid,)):raise ValidationError('Оқытушы табылмады.')
            role=db.one(cn,'SELECT id FROM dbo.Roles WHERE code=?',(role_code,))
            uid=db.insert(cn,'Users',dict(email=address,full_name=name,password_hash=generate_password_hash(pw),role_id=role['id'],student_id=sid,teacher_id=tid))
            db.audit(cn,g.user['id'],'create_user','Users',uid)
        flash('Пайдаланушы жасалды.','success');return redirect('/admin/users')
    return render_template('user_form.html',title='Пайдаланушы қосу',roles=roles_list,students=students,teachers=teachers)

@bp.post('/admin/users/<int:id>/toggle')
@roles('admin')
def user_toggle(id):
    if id==g.user['id']:raise ValidationError('Өз тіркелгіңізді бұғаттау мүмкін емес.')
    with db.transaction(True) as cn:
        row=db.one(cn,'SELECT * FROM dbo.Users WHERE id=?',(id,))
        if not row:abort(404)
        if row['approval_status']!='approved':raise ValidationError('Алдымен қызметкердің тіркелу өтінімін қарап, растаңыз.')
        cn.execute('UPDATE dbo.Users SET is_active=?,security_version=security_version+1 WHERE id=?',not row['is_active'],id)
        db.audit(cn,g.user['id'],'toggle_access','Users',id)
    flash('Қолжетімділік жаңартылды.','success');return redirect('/admin/users')

@bp.post('/admin/users/<int:id>/review')
@roles('admin')
def user_review(id):
    decision=request.form.get('decision')
    if decision not in ('approve','reject'):raise ValidationError('Растау немесе қабылдамау әрекетін таңдаңыз.')
    note=text(request.form.get('note'),'Себебі',300,decision=='approve')
    with db.transaction(True) as cn:
        row=db.one(cn,"SELECT u.*,r.code role_code FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE u.id=?",(id,))
        if not row:abort(404)
        if row['approval_status']!='pending' or row['role_code'] not in ('coordinator','admin'):
            raise ValidationError('Бұл өтінім бұрын қаралған немесе қызметкердің тіркелу өтінімі емес.')
        approved=decision=='approve'
        cn.execute('UPDATE dbo.Users SET approval_status=?,approval_note=?,is_active=?,security_version=security_version+1 WHERE id=?',
            'approved' if approved else 'rejected',note,approved,id)
        db.audit(cn,g.user['id'],'approve_staff' if approved else 'reject_staff','Users',id,'Рөл: '+row['role_code']+'. '+note)
    flash('Қызметкер тіркелгісі расталды.' if approved else 'Өтінім қабылданбады. Себебі сақталды.','success')
    return redirect('/admin/users?status=pending')

@bp.get('/admin/audit')
@roles('admin')
def audit():
    q=text(request.args.get('q'),'Іздеу',100,True)
    action=text(request.args.get('action'),'Әрекет',100,True)
    clause=' WHERE 1=1';params=[]
    if q:
        clause+=' AND (u.full_name LIKE ? OR a.action LIKE ? OR a.entity LIKE ? OR a.details LIKE ?)'
        params+=['%'+q+'%']*4
    if action:
        clause+=' AND a.action=?';params.append(action)
    with db.transaction() as cn:
        items=db.rows(cn,'SELECT TOP 200 a.*,u.full_name FROM dbo.AuditLog a LEFT JOIN dbo.Users u ON u.id=a.user_id'+clause+' ORDER BY a.id DESC',params)
        actions=db.rows(cn,'SELECT DISTINCT action FROM dbo.AuditLog WHERE action IS NOT NULL ORDER BY action')
    return render_template('audit.html',title='Әрекеттер журналы',items=items,actions=actions)

@bp.get('/admin/audit/export.csv')
@roles('admin')
def audit_export():
    q=text(request.args.get('q'),'Іздеу',100,True)
    action=text(request.args.get('action'),'Әрекет',100,True)
    clause=' WHERE 1=1';params=[]
    if q:
        clause+=' AND (u.full_name LIKE ? OR a.action LIKE ? OR a.entity LIKE ? OR a.details LIKE ?)'
        params+=['%'+q+'%']*4
    if action:
        clause+=' AND a.action=?';params.append(action)
    with db.transaction() as cn:
        items=db.rows(cn,'SELECT TOP 2000 a.created_at,a.action,a.entity,a.entity_id,a.details,u.full_name FROM dbo.AuditLog a LEFT JOIN dbo.Users u ON u.id=a.user_id'+clause+' ORDER BY a.id DESC',params)
    out=io.StringIO(newline='')
    writer=csv.writer(out)
    writer.writerow(['Уақыт','Пайдаланушы','Әрекет','Жазба','Жазба нөмірі','Мәлімет'])
    for row in items:
        writer.writerow([row['created_at'],row['full_name'] or 'Орнату CLI',row['action'],row['entity'],row['entity_id'] or '',row['details'] or ''])
    response=Response('\ufeff'+out.getvalue(),mimetype='text/csv')
    response.headers['Content-Disposition']='attachment; filename=academicarm-audit.csv'
    return response
