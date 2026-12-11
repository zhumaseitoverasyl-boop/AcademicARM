import argparse,getpass,os,re,secrets,hashlib
from pathlib import Path
from datetime import datetime,timedelta,timezone
from dotenv import load_dotenv,set_key
from werkzeug.security import generate_password_hash
from app import db,services,auth
from app.core import now,TZ
ROOT=Path(__file__).resolve().parent

def run_sql(name):
    database=os.getenv('DB_NAME','AcademicARM')
    if not re.fullmatch(r'AcademicARM(?:_[A-Za-z0-9]+)*',database):raise ValueError('DB_NAME must start with AcademicARM.')
    content=(ROOT/'sql'/name).read_text(encoding='utf-8').replace('AcademicARM',database)
    cn=db.connect('master',True)
    try:
        for batch in re.split(r'^\s*GO\s*$',content,flags=re.M|re.I):
            if batch.strip():
                cur=cn.execute(batch)
                while cur.nextset():pass
    except Exception:
        cn.execute('IF @@TRANCOUNT>0 ROLLBACK');raise
    finally:cn.close()

def configure():
    path=ROOT/'.env'
    if not path.exists():path.write_text((ROOT/'.env.example').read_text(encoding='utf-8'),encoding='utf-8')
    load_dotenv(path)
    if len(os.getenv('SECRET_KEY',''))<32:set_key(str(path),'SECRET_KEY',secrets.token_hex(32))
    load_dotenv(path,override=True)

def create_user(cn,email,name,pw,role='admin',student_id=None,teacher_id=None):
    rid=db.one(cn,'SELECT id FROM dbo.Roles WHERE code=?',(role,))['id']
    return db.insert(cn,'Users',dict(email=email.lower(),full_name=name,password_hash=generate_password_hash(pw),role_id=rid,student_id=student_id,teacher_id=teacher_id))

def demo():
    with db.transaction(True) as cn:
        if db.one(cn,"SELECT id FROM dbo.AuditLog WHERE action='demo_seed'"):return
        user=db.one(cn,"SELECT TOP 1 u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE r.code='admin' ORDER BY u.id")
        if not user:raise ValueError('Create an administrator first.')
        students=db.rows(cn,"SELECT * FROM dbo.Students WHERE student_number LIKE 'DEMO-%' ORDER BY id")
        courses=db.rows(cn,'SELECT * FROM dbo.Courses ORDER BY id')
        if len(students)<3 or len(courses)<3:raise ValueError('Run seed first.')
        for si,ci,score,state in [(0,0,'35','scored'),(0,1,'44','scored'),(1,0,'40','scored'),(2,2,'','absent'),(1,1,'77','scored')]:
            services.assess(cn,dict(student_id=students[si]['id'],course_id=courses[ci]['id'],initial_score=score,assessment_status=state),user)
        def plan(ci,offset,room):
            date=datetime.now(TZ).replace(hour=10,minute=0,second=0,microsecond=0)+timedelta(days=offset)
            return services.plan(cn,dict(course_id=courses[ci]['id'],starts_at=date.strftime('%Y-%m-%dT%H:%M'),duration=60,room=room,capacity=20),user)
        future=plan(1,3,'ДЕМО 302')
        debt=db.one(cn,'SELECT d.id FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.student_id=? AND e.course_id=?',(students[0]['id'],courses[1]['id']))
        services.book(cn,debt['id'],future,user)
        previous=plan(0,-2,'ДЕМО 201')
        debt=db.one(cn,'SELECT d.id FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.student_id=? AND e.course_id=?',(students[1]['id'],courses[0]['id']))
        bid=services.book(cn,debt['id'],previous,user)
        services.grade(cn,bid,dict(score='72',outcome='score',notes='ДЕМО қайта тапсыру'),user)
        cn.execute("UPDATE dbo.Debts SET deadline=DATEADD(day,-3,CAST(DATEADD(hour,5,SYSUTCDATETIME()) AS date)) WHERE status='open'")
        db.audit(cn,user['id'],'demo_seed','Demo')
    print('Fictional academic workflow created.')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['configure','init-db','seed','demo','seed-student-schedule','bootstrap-local','create-user','reset-password','issue-reset','check-db'])
    parser.add_argument('--student-id',type=int)
    parser.add_argument('--start',help='Demo retakes start date, YYYY-MM-DD; defaults to next Monday.')
    parser.add_argument('--email',default='admin@academicarm.local');parser.add_argument('--name',default='Жүйе әкімшісі')
    parser.add_argument('--role',choices=['admin','coordinator'],default='admin')
    args=parser.parse_args();load_dotenv(ROOT/'.env')
    if args.command=='configure':configure();print('.env configured. Set your SQL Server connection.');return
    if args.command=='init-db':run_sql('01_schema.sql');print('AcademicARM schema ready.');return
    if args.command=='seed':run_sql('02_demo.sql');print('Fictional demo catalogs ready.');return
    if args.command=='demo':demo();return
    if args.command=='seed-student-schedule':
        from app.demo_schedule import seed_student
        from app.core import day
        if not args.student_id:parser.error('--student-id is required')
        with db.transaction(True) as cn:
            actor=db.one(cn,"SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE r.code='admin' AND u.is_active=1 ORDER BY u.id")
            if not actor:raise ValueError('An active administrator is required.')
            result=seed_student(cn,args.student_id,actor,day(args.start) if args.start else None)
        print(result);return
    if args.command=='bootstrap-local':
        configure();run_sql('01_schema.sql');run_sql('02_demo.sql');run_sql('04_academic_schedule.sql')
        with db.transaction(True) as cn:
            if not db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(args.email,)):
                pw=secrets.token_urlsafe(18)+'9A'
                create_user(cn,args.email,args.name,pw)
                set_key(str(ROOT/'.env'),'LOCAL_ADMIN_EMAIL',args.email);set_key(str(ROOT/'.env'),'LOCAL_ADMIN_PASSWORD',pw)
        demo();print('Local setup ready. Administrator login is in .env.');return
    if args.command=='check-db':
        with db.transaction() as cn:print(db.one(cn,'SELECT DB_NAME() name,(SELECT COUNT(*) FROM sys.tables) tables,(SELECT COUNT(*) FROM sys.foreign_keys) foreign_keys'))
        return
    if args.command=='issue-reset':
        token=secrets.token_urlsafe(40)
        with db.transaction(True) as cn:
            user=db.one(cn,'SELECT id FROM dbo.Users WHERE email=? AND is_active=1',(args.email,))
            if not user:raise ValueError('Account not found.')
            cn.execute('UPDATE dbo.PasswordResetTokens SET used_at=SYSUTCDATETIME() WHERE user_id=? AND used_at IS NULL',user['id'])
            db.insert(cn,'PasswordResetTokens',dict(user_id=user['id'],token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=now()+timedelta(minutes=30)))
        print('One-time link, valid for 30 minutes: http://127.0.0.1:'+os.getenv('PORT','5080')+'/reset/'+token);return
    pw=getpass.getpass('Password (12-128 characters, letter and digit): ')
    auth.password(pw,getpass.getpass('Repeat password: '))
    with db.transaction(True) as cn:
        if args.command=='create-user':uid=create_user(cn,args.email,args.name,pw,args.role)
        else:
            user=db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(args.email,))
            if not user:raise ValueError('Account not found.')
            uid=user['id'];auth.set_password(cn,uid,pw)
        db.audit(cn,None,args.command,'Users',uid)
    print('Account saved. Password stored as scrypt hash.')
if __name__=='__main__':main()
