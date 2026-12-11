import uuid
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import pytest
from werkzeug.security import check_password_hash
from app import db,services,auth
from app.core import TZ,ValidationError
from conftest import post,login
PW='Student-Password-2026!'

def register(app,**overrides):
    c=app.test_client();c.environ_base['REMOTE_ADDR']='10.2.'+str(int(uuid.uuid4().hex[:2],16))+'.'+str(int(uuid.uuid4().hex[:2],16))
    key=uuid.uuid4().hex
    data=dict(email=key+'@example.test',full_name='ТЕСТ Тіркелу',phone='',password=PW,confirm=PW);data.update(overrides)
    c.get('/register');r=post(c,'/register',data)
    return c,r,data

def actor():
    with db.transaction() as cn:return db.one(cn,"SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE u.email='qa.admin@example.test'")

def assess(fresh,score=30,state='scored'):
    with db.transaction(True) as cn:
        services.assess(cn,dict(fresh,assessment_status=state,initial_score=str(score)),actor())
        return db.one(cn,'SELECT d.* FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.student_id=? AND e.course_id=?',(fresh['student_id'],fresh['course_id']))

def session(fresh,days=-2,capacity=20,minute=None):
    # Isolate time intervals by course id; no shared teacher conflict across tests.
    date=datetime(2030,1,1,tzinfo=TZ)+timedelta(days=fresh['course_id']) if days>0 else datetime(2025,1,1,tzinfo=TZ)+timedelta(days=fresh['course_id'])
    if minute is not None:date+=timedelta(minutes=minute)
    with db.transaction(True) as cn:return services.plan(cn,dict(course_id=fresh['course_id'],starts_at=date.strftime('%Y-%m-%dT%H:%M'),duration=60,capacity=capacity,room='ТЕСТ '+str(fresh['course_id'])+' '+str(minute)),actor())

def test_registration_choice_separates_student_and_staff(app):
    c=app.test_client()
    choice=c.get('/register')
    assert choice.status_code==200
    text=choice.get_data(as_text=True)
    assert 'Студент ретінде тіркелу' in text
    assert 'Қызметкер ретінде тіркелу' in text
    assert 'Администратор ретінде тіркелу' not in text
    student=c.get('/register?role=student')
    assert student.status_code==200
    assert 'Аты-жөніңіз' in student.get_data(as_text=True)
    staff_choice=c.get('/register?role=staff')
    assert staff_choice.status_code==200
    assert 'Тіркелу өтінімін жіберу' in staff_choice.get_data(as_text=True)
    staff_login=c.get('/login?staff=1')
    assert staff_login.status_code==200
    assert 'Қызметкер ретінде кіру' in staff_login.get_data(as_text=True)

def test_staff_login_rejects_student_account(app):
    c,r,data=register(app)
    assert r.status_code==302
    staff_client=app.test_client()
    staff_client.get('/login?staff=1')
    response=post(staff_client,'/login?staff=1',dict(email=data['email'],password=PW))
    assert response.status_code==200
    assert 'Қызметкер ретінде кіру' in response.get_data(as_text=True)
    with staff_client.session_transaction() as session:
        assert 'uid' not in session

def test_admin_user_search_and_audit_export(admin):
    users=admin.get('/admin/users?q=qa.admin&role=admin&status=active&sort=name')
    assert users.status_code==200
    assert 'qa.admin' in users.get_data(as_text=True)
    audit=admin.get('/admin/audit')
    assert audit.status_code==200
    assert 'Есеп құру' in audit.get_data(as_text=True)
    assert 'Басып шығару' in audit.get_data(as_text=True)
    assert 'Файлға сақтау · CSV' in audit.get_data(as_text=True)
    export=admin.get('/admin/audit/export.csv')
    assert export.status_code==200
    assert export.mimetype=='text/csv'
    assert 'Уақыт' in export.get_data(as_text=True)

def test_public_and_registration_email_no_username(app):
    c,r,data=register(app,role='admin',student_id='1')
    assert r.status_code==302
    with db.transaction() as cn:
        u=db.one(cn,'SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE email=?',(data['email'],))
        s=db.one(cn,'SELECT * FROM dbo.Students WHERE id=?',(u['student_id'],))
    assert u['role']=='student' and s['status']=='pending'
    assert check_password_hash(u['password_hash'],PW)
    assert c.get('/').status_code==200 and 'Тіркелу сәтті' in c.get('/').get_data(as_text=True)
    for path in ['/catalog/students','/assessments','/reports','/admin/users','/admin/audit']:
        assert c.get(path).status_code==403

def test_student_notifications_show_only_active_debts(app,fresh):
    debt=assess(fresh)
    student=app.test_client()
    login(student,fresh['user']['email'],PW)
    response=student.get('/notifications')
    assert response.status_code==200
    assert f"«ТЕСТ Пән {fresh['user']['email'].split('@')[0]}» пәнінен академиялық қарыз бар" in response.get_data(as_text=True)
    with db.transaction(True) as cn:
        cn.execute("UPDATE dbo.Debts SET status='resolved',resolved_at=SYSUTCDATETIME() WHERE id=?",debt['id'])
    response=student.get('/notifications')
    assert 'Жаңа хабарлама жоқ' in response.get_data(as_text=True)

def test_timetable_is_filtered_to_student_group(app,fresh):
    with db.transaction(True) as cn:
        cn.execute("INSERT dbo.ClassSchedules(course_id,weekday,starts_at,ends_at,room,class_type) VALUES(?,1,'09:00','10:30',N'ТЕСТ аудиториясы','L')",fresh['course_id'])
    student=app.test_client()
    login(student,fresh['user']['email'],PW)
    response=student.get('/timetable')
    assert response.status_code==200
    content=response.get_data(as_text=True)
    assert 'ТЕСТ Пән '+fresh['user']['email'].split('@')[0] in content
    assert 'ТЕСТ аудиториясы' in content
    assert 'Go программалау тілінің негіздері' not in content

def test_staff_timetable_contains_seeded_subjects(admin):
    content=admin.get('/timetable').get_data(as_text=True)
    for subject in ['Go программалау тілінің негіздері','Ақпаратты зиянды бағдарламалық жасақтамадан қорғау',
                    'Ақпараттық жүйелердің қолданбалы бағдарламалық жасақтамасы','Желілік бағдарламалау',
                    'Жүйелік талдау және шешім қабылдау теориясы','Мобильді қосымшаларды Kotlin әзірлеу']:
        assert subject in content
    assert 'OYaPG 123252-1-L' in content

@pytest.mark.parametrize('changes',[{'email':'bad'},{'password':'short','confirm':'short'},{'confirm':'different-password'},{'full_name':''}])
def test_registration_invalid(app,changes):
    _,r,data=register(app,**changes)
    assert r.status_code==200
    with db.transaction() as cn:assert not db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(data['email'],))

def test_registration_duplicate_and_transaction_rollback(app,monkeypatch):
    _,r,data=register(app);assert r.status_code==302
    _,r,_=register(app,**data);assert r.status_code==200
    with db.transaction() as cn:assert db.one(cn,'SELECT COUNT(*) n FROM dbo.Students WHERE email=?',(data['email'],))['n']==1
    key=uuid.uuid4().hex+'@example.test'
    def fail(*args,**kwargs):raise RuntimeError('Injected failure')
    monkeypatch.setattr(db,'audit',fail)
    with pytest.raises(RuntimeError):register(app,email=key)
    with db.transaction() as cn:assert not db.one(cn,'SELECT id FROM dbo.Students WHERE email=?',(key,))

def test_full_academic_workflow_sql_http(app,admin,fresh):
    response=post(admin,'/assessments',dict(fresh,assessment_status='scored',initial_score='35'))
    assert response.status_code==302
    with db.transaction() as cn:d=db.one(cn,'SELECT d.* FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.student_id=?',(fresh['student_id'],))
    sid=session(fresh)
    assert post(admin,f"/debts/{d['id']}/book",dict(session_id=sid)).status_code==302
    with db.transaction() as cn:b=db.one(cn,'SELECT * FROM dbo.RetakeBookings WHERE debt_id=?',(d['id'],))
    assert post(admin,f"/bookings/{b['id']}/grade",dict(outcome='score',score='72',notes='ТЕСТ')).status_code==302
    with db.transaction() as cn:
        final=db.one(cn,'SELECT * FROM dbo.Debts WHERE id=?',(d['id'],))
        result=db.one(cn,'SELECT * FROM dbo.RetakeBookings WHERE id=?',(b['id'],))
        events=db.rows(cn,'SELECT * FROM dbo.DebtEvents WHERE debt_id=?',(d['id'],))
    assert final['status']=='resolved' and final['resolved_at']
    assert result['status']=='passed' and result['score']==72 and len(events)==3
    student=app.test_client();login(student,fresh['user']['email'],PW)
    for path in ['/', '/debts',f"/debts/{d['id']}",'/sessions',f'/sessions/{sid}',f"/debts/{d['id']}/print",'/export/debts.csv','/profile']:
        assert student.get(path).status_code==200,path
    assert 'Өтелді' in student.get(f"/debts/{d['id']}").get_data(as_text=True)

@pytest.mark.parametrize('score,state,expected',[(50,'scored',False),(100,'scored',False),(49.99,'scored',True),(0,'absent',True),(0,'pending',False)])
def test_automatic_detection_boundary(app,fresh,score,state,expected):
    assert bool(assess(fresh,score,state)) is expected

@pytest.mark.parametrize('score',['-1','101','NaN','Infinity','1.234'])
def test_invalid_grade_no_orphans(app,admin,fresh,score):
    r=post(admin,'/assessments',dict(fresh,assessment_status='scored',initial_score=score))
    assert r.status_code==400
    with db.transaction() as cn:assert not db.one(cn,'SELECT id FROM dbo.Enrollments WHERE student_id=?',(fresh['student_id'],))

def test_failed_retake_reopens_and_history_is_immutable(app,fresh):
    d=assess(fresh);sid=session(fresh)
    with db.transaction(True) as cn:bid=services.book(cn,d['id'],sid,actor());services.grade(cn,bid,dict(outcome='score',score=49),actor())
    with db.transaction() as cn:assert db.one(cn,'SELECT status FROM dbo.Debts WHERE id=?',(d['id'],))['status']=='open'
    with pytest.raises(ValidationError):
        with db.transaction(True) as cn:services.grade(cn,bid,dict(outcome='score',score=99),actor())
    sid2=session(fresh,minute=100)
    with db.transaction(True) as cn:
        bid2=services.book(cn,d['id'],sid2,actor());services.grade(cn,bid2,dict(outcome='score',score=50),actor())
    with db.transaction() as cn:assert db.one(cn,'SELECT COUNT(*) n FROM dbo.RetakeBookings WHERE debt_id=?',(d['id'],))['n']==2

def test_ownership_student_teacher_and_export(app,admin,fresh):
    d=assess(fresh);sid=session(fresh)
    other,_,_=register(app)
    for path in [f"/debts/{d['id']}",f"/debts/{d['id']}/print",f'/sessions/{sid}']:assert other.get(path).status_code==404
    assert post(other,f"/debts/{d['id']}/book",dict(session_id=sid)).status_code==404
    assert fresh['user']['email'] not in other.get('/export/debts.csv').get_data(as_text=True)
    teacher=app.test_client();login(teacher,'qa.teacher2@example.test')
    assert teacher.get(f"/debts/{d['id']}").status_code==404
    assert teacher.get(f'/sessions/{sid}').status_code==403
    assert post(teacher,'/assessments',dict(fresh,assessment_status='scored',initial_score=90)).status_code==403
    assert post(other,'/assessments',dict(fresh,assessment_status='scored',initial_score=90)).status_code==403

def test_capacity_duplicate_and_cancel_releases(app,fresh):
    d=assess(fresh);sid=session(fresh,capacity=1)
    with db.transaction(True) as cn:services.book(cn,d['id'],sid,actor())
    with pytest.raises(ValidationError):
        with db.transaction(True) as cn:services.book(cn,d['id'],sid,actor())
    with db.transaction(True) as cn:services.cancel_session(cn,sid,actor())
    with db.transaction() as cn:
        assert db.one(cn,'SELECT status FROM dbo.Debts WHERE id=?',(d['id'],))['status']=='open'
        assert db.one(cn,'SELECT status FROM dbo.RetakeBookings WHERE debt_id=?',(d['id'],))['status']=='cancelled'

def test_schedule_overlap_and_future_grade_denied(app,admin,fresh):
    d=assess(fresh);sid=session(fresh,days=1)
    with pytest.raises(ValidationError):session(fresh,days=1,minute=30)
    with db.transaction(True) as cn:bid=services.book(cn,d['id'],sid,actor())
    assert post(admin,f'/bookings/{bid}/grade',dict(outcome='score',score=80)).status_code==400

def test_booking_atomic_rollback(app,fresh,monkeypatch):
    d=assess(fresh);sid=session(fresh)
    def fail(*args,**kwargs):raise RuntimeError('Injected failure')
    monkeypatch.setattr(services,'event',fail)
    with pytest.raises(RuntimeError):
        with db.transaction(True) as cn:services.book(cn,d['id'],sid,actor())
    with db.transaction() as cn:
        assert not db.one(cn,'SELECT id FROM dbo.RetakeBookings WHERE debt_id=?',(d['id'],))
        assert db.one(cn,'SELECT status FROM dbo.Debts WHERE id=?',(d['id'],))['status']=='open'

def test_concurrent_double_booking_only_one(app,fresh):
    d=assess(fresh);sid=session(fresh)
    user=actor()
    def worker():
        try:
            with db.transaction(True) as cn:services.book(cn,d['id'],sid,user)
            return True
        except ValidationError:return False
    with ThreadPoolExecutor(max_workers=2) as pool:assert sorted(pool.map(lambda _:worker(),range(2)))==[False,True]

def test_sessions_revoked_password_reset_and_profile(app,fresh):
    a=app.test_client();b=app.test_client()
    login(a,fresh['user']['email'],PW);login(b,fresh['user']['email'],PW)
    assert post(a,'/profile',dict(action='password',current_password=PW,password='Changed-Password-2026!',confirm='Changed-Password-2026!')).status_code==302
    assert b.get('/debts').location=='/login'
    assert a.get('/profile').status_code==200

def test_csrf_login_injection_and_lockout(app):
    c=app.test_client();c.get('/login')
    assert c.post('/login',data={'email':'x','password':'x'}).status_code==400
    assert login(c,"' OR 1=1 --",'x').status_code==200
    _,_,data=register(app)
    for _ in range(5):login(c,data['email'],'wrong-password')
    assert login(c,data['email'],PW).status_code==200

def test_all_staff_pages_catalog_forms_reports(admin):
    for path in ['/','/debts','/sessions','/sessions/new','/timetable','/notifications','/assessments','/reports','/admin/users','/admin/users/new','/admin/audit','/profile']+[f'/catalog/{key}{suffix}' for key in ['students','groups','teachers','subjects','courses'] for suffix in ['','/new']]:
        assert admin.get(path).status_code==200,path

def test_sql_seed_repeatable_and_checks(app):
    from manage import run_sql
    run_sql('01_schema.sql');run_sql('02_demo.sql')
    run_sql('04_academic_schedule.sql');run_sql('04_academic_schedule.sql')
    with db.transaction() as cn:
        assert db.one(cn,'SELECT COUNT(*) n FROM sys.tables')['n']==16
        assert db.one(cn,"SELECT COUNT(*) n FROM dbo.Roles")['n']==4
        assert db.one(cn,"SELECT COUNT(*) n FROM dbo.Users WHERE password_hash NOT LIKE 'scrypt:%'")['n']==0
        assert db.one(cn,"""SELECT COUNT(*) n FROM dbo.ClassSchedules cs
            JOIN dbo.Courses c ON c.id=cs.course_id
            JOIN dbo.Subjects s ON s.id=c.subject_id
            WHERE s.code IN ('OYaPG','ZIOVPO','PPOIS','SP','SATPR','RMPK') AND c.is_demo=0""")['n']==18
