import os,uuid
from pathlib import Path
import pytest
from dotenv import load_dotenv
from app import create_app,db
from manage import run_sql,create_user

@pytest.fixture(scope='session')
def app():
    load_dotenv(Path(__file__).resolve().parents[1]/'.env')
    original=os.environ.get('DB_NAME');name='AcademicARM_Test_'+uuid.uuid4().hex
    os.environ['DB_NAME']=name
    try:
        run_sql('01_schema.sql');run_sql('02_demo.sql');run_sql('04_academic_schedule.sql')
        application=create_app({'TESTING':True,'SECRET_KEY':'test-only-secret-with-at-least-32-characters'})
        with db.transaction(True) as cn:
            admin=create_user(cn,'qa.admin@example.test','ТЕСТ Әкімші','Admin-Password-2026!')
            teacher=db.one(cn,'SELECT TOP 1 id FROM dbo.Teachers ORDER BY id')['id']
            create_user(cn,'qa.teacher@example.test','ТЕСТ Оқытушы','Admin-Password-2026!','teacher',teacher_id=teacher)
            teacher2=db.one(cn,'SELECT TOP 1 id FROM dbo.Teachers WHERE id<>? ORDER BY id',(teacher,))['id']
            create_user(cn,'qa.teacher2@example.test','ТЕСТ Оқытушы 2','Admin-Password-2026!','teacher',teacher_id=teacher2)
        yield application
    finally:
        assert name.startswith('AcademicARM_Test_') and len(name)==49
        with db.connect('master',True) as cn:
            cn.execute(f'IF DB_ID(?) IS NOT NULL BEGIN ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [{name}]; END',name)
        if original is None:os.environ.pop('DB_NAME',None)
        else:os.environ['DB_NAME']=original

def post(client,path,data=None):
    with client.session_transaction() as s:token=s.get('csrf','')
    return client.post(path,data=dict(data or {},csrf=token))

def login(client,address='qa.admin@example.test',password='Admin-Password-2026!'):
    client.get('/login');return post(client,'/login',dict(email=address,password=password))

@pytest.fixture
def admin(app):
    c=app.test_client();assert login(c).status_code==302;return c

@pytest.fixture
def fresh(app):
    key=uuid.uuid4().hex[:8]
    with db.transaction(True) as cn:
        group=db.insert(cn,'StudentGroups',dict(name='ТЕСТ '+key,program='ТЕСТ бағдарлама',course_year=2))
        student=db.insert(cn,'Students',dict(full_name='ТЕСТ Студент '+key,student_number='T-'+key,group_id=group,email=key+'@example.test',status='active'))
        subject=db.insert(cn,'Subjects',dict(code='T-'+key,name='ТЕСТ Пән '+key,credits=5))
        teacher=db.one(cn,'SELECT TOP 1 id FROM dbo.Teachers ORDER BY id')['id']
        course=db.insert(cn,'Courses',dict(subject_id=subject,group_id=group,teacher_id=teacher,academic_year='2026-2027',semester=3,pass_score=50,debt_deadline='2027-01-10'))
        uid=create_user(cn,key+'@example.test','ТЕСТ Студент '+key,'Student-Password-2026!','student',student_id=student)
        user=db.one(cn,"SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE u.id=?",(uid,))
    return dict(group_id=group,student_id=student,subject_id=subject,course_id=course,teacher_id=teacher,user=user)
