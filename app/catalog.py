from . import db
from .core import text,email,number,ident,day,ValidationError
# Field definitions are server-owned. Table/column names never come from request data.
CATALOG={
 'students':dict(table='Students',title='Студенттер',fields=[('full_name','Аты-жөні','text'),('student_number','Студент нөмірі','optional'),('group_id','Тобы','group'),('email','Email','email'),('phone','Телефон','optional'),('status','Оқу күйі','student_status')]),
 'groups':dict(table='StudentGroups',title='Академиялық топтар',fields=[('name','Топ атауы','text'),('program','Білім беру бағдарламасы','text'),('course_year','Курс','year')]),
 'teachers':dict(table='Teachers',title='Оқытушылар',fields=[('full_name','Аты-жөні','text'),('email','Email','email'),('department','Кафедра','text')]),
 'subjects':dict(table='Subjects',title='Пәндер',fields=[('code','Пән коды','text'),('name','Пән атауы','text'),('credits','Кредит саны','credits')]),
 'courses':dict(table='Courses',title='Оқу пәндері',fields=[('subject_id','Пән','subject'),('group_id','Топ','group'),('teacher_id','Оқытушы','teacher'),('academic_year','Оқу жылы','academic_year'),('semester','Семестр','semester'),('pass_score','Өту балы','score'),('debt_deadline','Қарызды өтеу мерзімі','date')])
}
LIMITS={'full_name':150,'student_number':40,'name':160,'program':160,'email':160,'phone':30,'department':150,'code':30,'academic_year':9}
def validate(key,form):
    import re
    data={}
    for name,label,kind in CATALOG[key]['fields']:
        value=form.get(name)
        if kind in ('group','teacher','subject'):data[name]=ident(value) if value else None
        elif kind=='email':data[name]=email(value)
        elif kind=='student_status':
            if value not in ('pending','active','graduated'):raise ValidationError('Оқу күйі қате.')
            data[name]=value
        elif kind=='date':data[name]=day(value)
        elif kind in ('year','credits','semester','score'):
            lo,hi={'year':(1,8),'credits':(0.1,30),'semester':(1,12),'score':(1,100)}[kind]
            data[name]=number(value,label,lo,hi,kind in ('year','semester'))
        else:
            data[name]=text(value,label,LIMITS.get(name,160),kind=='optional')
            if name=='student_number' and not data[name]:data[name]=None
            if name=='academic_year' and not re.fullmatch(r'20\d{2}-20\d{2}',data[name]):raise ValidationError('Оқу жылының үлгісі: 2026-2027.')
    if key=='groups':data['name']=text(data['name'],'Топ атауы',40)
    if key=='students' and data['status']=='active' and (not data['student_number'] or not data['group_id']):
        raise ValidationError('Белсенді студентке топ пен студент нөмірін көрсетіңіз.')
    if key=='courses' and any(not data[x] for x in ('group_id','subject_id','teacher_id')):raise ValidationError('Пән, топ және оқытушы міндетті.')
    return data

def choices(cn):
    return {'group':db.rows(cn,'SELECT id,name FROM dbo.StudentGroups WHERE is_active=1 ORDER BY name'),
      'teacher':db.rows(cn,'SELECT id,full_name name FROM dbo.Teachers WHERE is_active=1 ORDER BY full_name'),
      'subject':db.rows(cn,'SELECT id,name FROM dbo.Subjects WHERE is_active=1 ORDER BY name'),
      'student_status':[dict(id=k,name=v) for k,v in [('pending','Растауды күтеді'),('active','Белсенді'),('graduated','Оқуын аяқтаған')]]}

def ensure_links(cn,key,data):
    links={'group_id':'StudentGroups','subject_id':'Subjects','teacher_id':'Teachers'}
    for field,table in links.items():
        if data.get(field) and not db.one(cn,f'SELECT id FROM dbo.{table} WHERE id=? AND is_active=1',(data[field],)):
            raise ValidationError('Таңдалған байланысты жазба мұрағатталған немесе жоқ.')

def archive_guard(cn,key,id):
    sql={
    'students':"SELECT TOP 1 b.id FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.student_id=? AND b.status='scheduled'",
    'courses':"SELECT TOP 1 d.id FROM dbo.Debts d JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE e.course_id=? AND d.status IN ('open','scheduled')",
    'teachers':"SELECT TOP 1 id FROM dbo.Courses WHERE teacher_id=? AND is_active=1",
    'groups':"SELECT TOP 1 id FROM dbo.Students WHERE group_id=? AND is_active=1",
    'subjects':"SELECT TOP 1 id FROM dbo.Courses WHERE subject_id=? AND is_active=1"}
    if db.one(cn,sql[key],(id,)):raise ValidationError('Белсенді байланыстары бар жазбаны мұрағаттау мүмкін емес. Алдымен байланысты процесті аяқтаңыз.')
