from datetime import timedelta
from flask import abort
from . import db
from .core import ident,number,text,day,moment,now,ValidationError

DEBT_SQL="""SELECT d.*,e.student_id,e.course_id,e.pass_score,e.initial_score,e.assessment_status,
 s.full_name student_name,s.student_number,s.email student_email,grp.name group_name,
 sub.name subject_name,sub.credits,c.teacher_id,c.academic_year,c.semester,c.is_demo,t.full_name teacher_name
 FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id JOIN dbo.Students s ON s.id=e.student_id
 JOIN dbo.Courses c ON c.id=e.course_id JOIN dbo.Subjects sub ON sub.id=c.subject_id
 JOIN dbo.StudentGroups grp ON grp.id=c.group_id JOIN dbo.Teachers t ON t.id=c.teacher_id"""
COURSE_SQL="""SELECT c.*,sub.name subject_name,g.name group_name,t.full_name teacher_name
 FROM dbo.Courses c JOIN dbo.Subjects sub ON sub.id=c.subject_id
 JOIN dbo.StudentGroups g ON g.id=c.group_id JOIN dbo.Teachers t ON t.id=c.teacher_id"""
SESSION_SQL="""SELECT rs.*,sub.name subject_name,c.teacher_id,c.is_demo,t.full_name teacher_name,g.name group_name,
 (SELECT COUNT(*) FROM dbo.RetakeBookings b WHERE b.session_id=rs.id AND b.status<>'cancelled') booked
 FROM dbo.RetakeSessions rs JOIN dbo.Courses c ON c.id=rs.course_id JOIN dbo.Subjects sub ON sub.id=c.subject_id
 JOIN dbo.StudentGroups g ON g.id=c.group_id JOIN dbo.Teachers t ON t.id=c.teacher_id"""

def scope(user):
    if user['role']=='student':return ' AND e.student_id=?',[user['student_id']]
    if user['role']=='teacher':return ' AND c.teacher_id=?',[user['teacher_id']]
    return '',[]

def course(cn,id,user):
    row=db.one(cn,COURSE_SQL+' WHERE c.id=?',(ident(id),))
    if not row:abort(404)
    if user['role']=='student' or (user['role']=='teacher' and row['teacher_id']!=user['teacher_id']):abort(403)
    return row

def debt(cn,id,user):
    where,params=scope(user)
    item=db.one(cn,DEBT_SQL+' WHERE d.id=?'+where,[ident(id)]+params)
    if not item:abort(404)
    return item

def event(cn,id,uid,message):
    db.insert(cn,'DebtEvents',dict(debt_id=id,user_id=uid,event=message))
    db.audit(cn,uid,'debt_event','Debts',id,message)

def assess(cn,form,user):
    c=course(cn,form.get('course_id'),user)
    if not c['is_active']:raise ValidationError('Оқу пәні мұрағатталған.')
    s=db.one(cn,"SELECT * FROM dbo.Students WHERE id=? AND is_active=1 AND status='active'",(ident(form.get('student_id')),))
    if not s or s['group_id']!=c['group_id']:raise ValidationError('Студент белсенді болуы және осы топқа жатуы керек.')
    state=form.get('assessment_status')
    if state not in ('pending','scored','absent'):raise ValidationError('Бағалау күйін таңдаңыз.')
    score=number(form.get('initial_score'),'Бастапқы баға') if state=='scored' else None
    e=db.one(cn,'SELECT * FROM dbo.Enrollments WHERE student_id=? AND course_id=?',(s['id'],c['id']))
    if e:
        if str(e['version'])!=str(form.get('version','')):raise ValidationError('Баға өзгерген. Бетті жаңартыңыз.')
        if db.one(cn,'SELECT TOP 1 b.id FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id WHERE d.enrollment_id=?',(e['id'],)):
            raise ValidationError('Қайта тапсыруы бар бастапқы баға өзгертілмейді.')
        db.update(cn,'Enrollments',e['id'],dict(assessment_status=state,initial_score=score,version=e['version']+1))
        eid=e['id'];threshold=e['pass_score']
    else:
        threshold=c['pass_score']
        eid=db.insert(cn,'Enrollments',dict(student_id=s['id'],course_id=c['id'],assessment_status=state,initial_score=score,pass_score=threshold))
    existing=db.one(cn,'SELECT * FROM dbo.Debts WHERE enrollment_id=?',(eid,))
    failed=state=='absent' or (state=='scored' and score<threshold)
    if failed:
        reason='Емтиханға қатыспады' if state=='absent' else f'Бастапқы баға {score}; өту балы {threshold}'
        if existing:
            db.update(cn,'Debts',existing['id'],dict(reason=reason,status='open',resolved_at=None,version=existing['version']+1))
            did=existing['id']
        else:did=db.insert(cn,'Debts',dict(enrollment_id=eid,reason=reason,deadline=c['debt_deadline']))
        event(cn,did,user['id'],'Қарыз анықталды: '+reason)
    elif existing:
        db.update(cn,'Debts',existing['id'],dict(status='resolved' if state=='scored' else 'cancelled',resolved_at=now() if state=='scored' else None,version=existing['version']+1))
        event(cn,existing['id'],user['id'],'Бастапқы бағалау түзетілді')
    db.audit(cn,user['id'],'assessment','Enrollments',eid)
    return eid

def plan(cn,form,user,id=None):
    c=course(cn,form.get('course_id'),user)
    if not c['is_active']:raise ValidationError('Оқу пәні мұрағатталған.')
    start=moment(form.get('starts_at'));duration=number(form.get('duration'),'Ұзақтығы',15,480,True)
    end=start+timedelta(minutes=duration);room=text(form.get('room'),'Аудитория',80)
    capacity=number(form.get('capacity'),'Орын саны',1,500,True)
    if id:
        old=db.one(cn,'SELECT * FROM dbo.RetakeSessions WHERE id=?',(id,))
        if not old:abort(404)
        course(cn,old['course_id'],user)
        if str(old['version'])!=str(form.get('version')):raise ValidationError('Кесте өзгерген. Бетті жаңартыңыз.')
        if db.one(cn,"SELECT id FROM dbo.RetakeBookings WHERE session_id=? AND status<>'cancelled'",(id,)):raise ValidationError('Студенттер жазылған кестені өзгертуге болмайды. Қажет болса тоқтатып, жаңасын жасаңыз.')
    conflict=db.one(cn,"""SELECT TOP 1 rs.id FROM dbo.RetakeSessions rs JOIN dbo.Courses c ON c.id=rs.course_id
        WHERE rs.status<>'cancelled' AND rs.id<>? AND rs.starts_at<? AND rs.ends_at>?
        AND (c.teacher_id=? OR rs.room=?)""",(id or 0,end,start,c['teacher_id'],room))
    if conflict:raise ValidationError('Бұл уақытта оқытушы немесе аудитория бос емес.')
    data=dict(course_id=c['id'],starts_at=start,ends_at=end,room=room,capacity=capacity)
    if id:db.update(cn,'RetakeSessions',id,dict(data,version=old['version']+1))
    else:id=db.insert(cn,'RetakeSessions',dict(data,created_by=user['id']))
    db.audit(cn,user['id'],'plan','RetakeSessions',id)
    return id

def book(cn,did,sid,user):
    d=debt(cn,did,user)
    if d['status']!='open':raise ValidationError('Тек ашық қарызды қайта тапсыруға жазуға болады.')
    active=db.one(cn,"SELECT id FROM dbo.Students WHERE id=? AND is_active=1 AND status='active'",(d['student_id'],))
    if not active:raise ValidationError('Студенттің оқу деректері расталмаған немесе мұрағатталған.')
    s=db.one(cn,SESSION_SQL+' WHERE rs.id=?',(ident(sid),))
    if not s or s['status']!='open' or s['course_id']!=d['course_id']:raise ValidationError('Осы пәннің ашық қайта тапсыруын таңдаңыз.')
    if not db.one(cn,'SELECT id FROM dbo.Courses WHERE id=? AND is_active=1',(s['course_id'],)):raise ValidationError('Оқу пәні мұрағатталған.')
    if s['booked']>=s['capacity']:raise ValidationError('Бос орын қалмады.')
    if user['role']=='student' and s['starts_at']<=now():raise ValidationError('Өткен қайта тапсыруға жазылу мүмкін емес.')
    overlap=db.one(cn,"""SELECT TOP 1 b.id FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id
      JOIN dbo.Enrollments e ON e.id=d.enrollment_id JOIN dbo.RetakeSessions s ON s.id=b.session_id
      WHERE e.student_id=? AND b.status='scheduled' AND s.starts_at<? AND s.ends_at>?""",(d['student_id'],s['ends_at'],s['starts_at']))
    if overlap:raise ValidationError('Студенттің басқа қайта тапсыруымен уақыты қабаттасады.')
    bid=db.insert(cn,'RetakeBookings',dict(debt_id=d['id'],session_id=s['id'],created_by=user['id']))
    cn.execute("UPDATE dbo.Debts SET status='scheduled',version=version+1 WHERE id=?",d['id'])
    event(cn,d['id'],user['id'],'Қайта тапсыруға жазылды')
    return bid

def grade(cn,bid,form,user):
    b=db.one(cn,'SELECT b.*,s.starts_at,s.course_id FROM dbo.RetakeBookings b JOIN dbo.RetakeSessions s ON s.id=b.session_id WHERE b.id=?',(ident(bid),))
    if not b:abort(404)
    course(cn,b['course_id'],user)
    d=debt(cn,b['debt_id'],user)
    if b['status']!='scheduled' or d['status']!='scheduled':raise ValidationError('Бұл нәтиже бұрын сақталған немесе жазылу тоқтатылған.')
    if b['starts_at']>now():raise ValidationError('Қайта тапсыру уақыты әлі басталған жоқ.')
    if form.get('outcome') not in ('score','absent'):raise ValidationError('Нәтиже түрін таңдаңыз.')
    absent=form.get('outcome')=='absent'
    score=None if absent else number(form.get('score'),'Қайта тапсыру балы')
    status='absent' if absent else ('passed' if score>=d['pass_score'] else 'failed')
    notes=text(form.get('notes'),'Ескертпе',500,True)
    db.update(cn,'RetakeBookings',b['id'],dict(status=status,score=score,notes=notes,graded_by=user['id'],graded_at=now()))
    cn.execute('UPDATE dbo.Debts SET status=?,resolved_at=?,version=version+1 WHERE id=?','resolved' if status=='passed' else 'open',now() if status=='passed' else None,d['id'])
    message='Қайта тапсыру: '+({'passed':'өтті','failed':'өтпеді','absent':'қатыспады'}[status])
    event(cn,d['id'],user['id'],message+(f' ({score} балл)' if score is not None else ''))
    return d['id']

def cancel_session(cn,sid,user):
    s=db.one(cn,'SELECT * FROM dbo.RetakeSessions WHERE id=?',(sid,))
    if not s:abort(404)
    course(cn,s['course_id'],user)
    if s['status']=='cancelled':raise ValidationError('Қайта тапсыру бұрын тоқтатылған.')
    for b in db.rows(cn,"SELECT * FROM dbo.RetakeBookings WHERE session_id=? AND status='scheduled'",(sid,)):
        db.update(cn,'RetakeBookings',b['id'],dict(status='cancelled'))
        cn.execute("UPDATE dbo.Debts SET status='open',version=version+1 WHERE id=?",b['debt_id'])
        event(cn,b['debt_id'],user['id'],'Кесте тоқтатылды; қарыз қайта ашылды')
    db.update(cn,'RetakeSessions',sid,dict(status='cancelled',version=s['version']+1))
    db.audit(cn,user['id'],'cancel','RetakeSessions',sid)

def cancel_debt(cn,did,reason,user):
    if user['role'] not in ('admin','coordinator'):abort(403)
    d=debt(cn,did,user)
    if d['status'] not in ('open','scheduled'):raise ValidationError('Аяқталған қарыз өзгертілмейді.')
    reason=text(reason,'Тоқтату себебі',300)
    cn.execute("UPDATE dbo.RetakeBookings SET status='cancelled' WHERE debt_id=? AND status='scheduled'",did)
    cn.execute("UPDATE dbo.Debts SET status='cancelled',version=version+1 WHERE id=?",did)
    event(cn,did,user['id'],'Тоқтатылды: '+reason)
