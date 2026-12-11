import hashlib,hmac,secrets
from datetime import timedelta
from flask import Blueprint,render_template,request,session,g,redirect,url_for,flash,current_app
from werkzeug.security import generate_password_hash,check_password_hash
from . import db
from .core import email,text,now,ValidationError
bp=Blueprint('auth',__name__)

def password(value,confirm):
    if value!=confirm:raise ValidationError('Құпиясөздер сәйкес келмейді.')
    if not 12<=len(value)<=128 or not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValidationError('Құпиясөз: 12–128 таңба, кемінде әріп пен сан.')
    return value

def sign_in(user):
    session.clear();session.update(uid=user['id'],version=user['security_version'],csrf=secrets.token_urlsafe(32));session.permanent=True

def limit(scope,maximum=20):
    key=hmac.new(current_app.secret_key.encode(),f'{scope}:{request.remote_addr}'.encode(),hashlib.sha256).hexdigest()
    blocked=False
    with db.transaction(True) as cn:
        cn.execute('DELETE dbo.RateLimits WHERE window_start<DATEADD(day,-1,SYSUTCDATETIME())')
        row=db.one(cn,'SELECT * FROM dbo.RateLimits WHERE bucket_hash=?',(key,))
        if not row:db.insert(cn,'RateLimits',dict(bucket_hash=key,attempts=1))
        elif row['window_start']<now()-timedelta(minutes=15):db.update(cn,'RateLimits',row['id'],dict(attempts=1,window_start=now()))
        elif row['attempts']>=maximum:blocked=True
        else:cn.execute('UPDATE dbo.RateLimits SET attempts=attempts+1 WHERE id=?',row['id'])
    if blocked:raise ValidationError('Әрекет саны тым көп. 15 минуттан кейін қайталаңыз.')

def set_password(cn,id,value):
    cn.execute('UPDATE dbo.Users SET password_hash=?,security_version=security_version+1,failed_logins=0,locked_until=NULL WHERE id=?',generate_password_hash(value),id)
    cn.execute('UPDATE dbo.PasswordResetTokens SET used_at=SYSUTCDATETIME() WHERE user_id=? AND used_at IS NULL',id)

@bp.route('/register',methods=['GET','POST'])
def register():
    if g.user:return redirect('/')
    staff_registration=request.args.get('role')=='staff'
    values={}
    if request.method=='POST':
        values={k:v for k,v in request.form.items() if k not in ('password','confirm','csrf')}
        try:
            limit('register',15)
            address=email(request.form.get('email'));name=text(request.form.get('full_name'),'Аты-жөні',150)
            phone=text(request.form.get('phone'),'Телефон',30,True)
            value=password(request.form.get('password',''),request.form.get('confirm',''))
            requested_role=request.form.get('staff_role','coordinator') if staff_registration else 'student'
            if staff_registration and requested_role not in ('coordinator','admin'):
                raise ValidationError('Қызметкер рөлін дұрыс таңдаңыз.')
            with db.transaction(True) as cn:
                if db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(address,)) or db.one(cn,'SELECT id FROM dbo.Students WHERE email=?',(address,)):
                    raise ValidationError('Бұл email тіркелген. Жүйеге кіріңіз немесе әкімшіге хабарласыңыз.')
                sid=None if staff_registration else db.insert(cn,'Students',dict(full_name=name,email=address,phone=phone,status='pending'))
                role_code=requested_role
                role_row=db.one(cn,'SELECT id FROM dbo.Roles WHERE code=?',(role_code,))
                if not role_row:raise ValidationError('Тіркелу рөлі орнатылмаған. Әкімшіге хабарласыңыз.')
                role=role_row['id']
                uid=db.insert(cn,'Users',dict(email=address,full_name=name,password_hash=generate_password_hash(value),role_id=role,student_id=sid,
                    is_active=not staff_registration,approval_status='pending' if staff_registration else 'approved'))
                db.audit(cn,uid,'staff_registration' if staff_registration else 'register','Users',uid)
                user=db.one(cn,'SELECT * FROM dbo.Users WHERE id=?',(uid,))
            if staff_registration:
                flash('Қызметкер ретінде тіркелу өтінімі жіберілді. Әкімші растағаннан кейін осы email және құпиясөзбен кіре аласыз.','success')
                return redirect(url_for('auth.login',staff='1'))
            sign_in(user);flash('Тіркелгі ашылды. Жауапты қызметкер тобыңыз бен студент нөмірін растайды.','success')
            return redirect('/')
        except ValidationError as e:flash(str(e),'error')
    role=request.args.get('role')
    if role in ('student','staff') or request.method=='POST':
        return render_template('auth.html',title='Қызметкер ретінде тіркелу' if staff_registration else 'Студент ретінде тіркелу',
            mode='register',values=values,staff_registration=staff_registration)
    return render_template('auth.html',title='Тіркелу түрін таңдаңыз',mode='register_choice',values=values)

@bp.route('/login',methods=['GET','POST'])
def login():
    if g.user:return redirect('/')
    staff=request.args.get('staff')=='1'
    if request.method=='POST':
        try:
            limit('login',60)
            address=text(request.form.get('email'),'Email немесе қызметкер логині',160).lower()
            value=request.form.get('password','')
            valid=None
            with db.transaction(True) as cn:
                user=db.one(cn,"""SELECT u.*,r.code role_code FROM dbo.Users u
                    JOIN dbo.Roles r ON r.id=u.role_id
                    WHERE u.email=?""",(address,))
                if user and (not user['locked_until'] or user['locked_until']<=now()):
                    if staff and user['role_code']=='student':
                        flash('Бұл студент есептік жазбасы. Студент кіру формасын пайдаланыңыз.','error')
                        return render_template('auth.html',title='Қызметкер ретінде кіру',mode='login',values={},staff=True,
                            login_error='Бұл студент есептік жазбасы. Студент кіру формасын пайдаланыңыз.')
                    if check_password_hash(user['password_hash'],value):
                        if user['approval_status']!='approved':
                            message='Тіркелу өтінімі әкімшінің растауын күтуде.' if user['approval_status']=='pending' else 'Тіркелу өтінімі қабылданбады. Жүйе әкімшісіне хабарласыңыз.'
                            flash(message,'info')
                            return render_template('auth.html',title='Қызметкер ретінде кіру',mode='login',values={},staff=True)
                        if not user['is_active']:
                            flash('Тіркелгі бұғатталған. Жүйе әкімшісіне хабарласыңыз.','error')
                            return render_template('auth.html',title='Жүйеге кіру',mode='login',values={},staff=staff)
                        cn.execute('UPDATE dbo.Users SET failed_logins=0,locked_until=NULL WHERE id=?',user['id']);valid=user
                    else:
                        count=user['failed_logins']+1
                        db.update(cn,'Users',user['id'],dict(failed_logins=count,locked_until=now()+timedelta(minutes=15) if count>=5 else None))
            if valid:
                sign_in(valid);return redirect('/')
            flash('Кіру деректері қате немесе тіркелгі уақытша бұғатталған.','error')
        except ValidationError as e:flash(str(e),'error')
    title='Қызметкер ретінде кіру' if staff else 'Жүйеге кіру'
    return render_template('auth.html',title=title,mode='login',values={},staff=staff)

@bp.post('/logout')
def logout():session.clear();return redirect('/login')

@bp.route('/profile',methods=['GET','POST'])
def profile():
    if request.method=='POST':
        try:
            limit('profile',20)
            if request.form.get('action')=='password':
                value=password(request.form.get('password',''),request.form.get('confirm',''))
                with db.transaction(True) as cn:
                    user=db.one(cn,'SELECT * FROM dbo.Users WHERE id=?',(g.user['id'],))
                    if not check_password_hash(user['password_hash'],request.form.get('current_password','')):raise ValidationError('Қазіргі құпиясөз дұрыс емес.')
                    set_password(cn,user['id'],value);db.audit(cn,user['id'],'password_change','Users',user['id'])
                    user=db.one(cn,'SELECT * FROM dbo.Users WHERE id=?',(user['id'],))
                sign_in(user);flash('Құпиясөз өзгерді. Басқа сеанстар жабылды.','success')
            else:
                name=text(request.form.get('full_name'),'Аты-жөні',150)
                with db.transaction(True) as cn:
                    db.update(cn,'Users',g.user['id'],dict(full_name=name))
                    db.audit(cn,g.user['id'],'profile','Users',g.user['id'])
                flash('Профиль сақталды.','success')
            return redirect('/profile')
        except ValidationError as e:flash(str(e),'error')
    return render_template('profile.html',title='Профиль')

@bp.get('/forgot-password')
def forgot():return render_template('auth.html',title='Құпиясөзді қалпына келтіру',mode='forgot',values={})

@bp.route('/reset/<token>',methods=['GET','POST'])
def reset(token):
    digest=hashlib.sha256(token.encode()).hexdigest()
    with db.transaction(True) as cn:
        item=db.one(cn,'SELECT p.* FROM dbo.PasswordResetTokens p JOIN dbo.Users u ON u.id=p.user_id WHERE token_hash=? AND used_at IS NULL AND expires_at>SYSUTCDATETIME() AND u.is_active=1',(digest,))
        if not item:raise ValidationError('Сілтеме жарамсыз немесе мерзімі аяқталған.')
        if request.method=='POST':
            value=password(request.form.get('password',''),request.form.get('confirm',''))
            set_password(cn,item['user_id'],value);db.audit(cn,item['user_id'],'password_reset','Users',item['user_id'])
            session.clear();flash('Құпиясөз өзгертілді. Жүйеге кіріңіз.','success');return redirect('/login')
    return render_template('auth.html',title='Жаңа құпиясөз',mode='reset',values={})
