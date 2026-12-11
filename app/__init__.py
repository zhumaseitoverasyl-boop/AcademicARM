import os,secrets,hmac
from pathlib import Path
from datetime import timedelta,timezone
from dotenv import load_dotenv
from flask import Flask,g,session,request,redirect,url_for,render_template
import pyodbc
from . import db
from .core import ValidationError,LABELS,TZ,today,staff

ROOT=Path(__file__).resolve().parent.parent
def create_app(test_config=None):
    load_dotenv(ROOT/'.env')
    app=Flask(__name__)
    key=os.getenv('SECRET_KEY','')
    if len(key)<32:raise RuntimeError('Run python manage.py configure first.')
    app.config.update(SECRET_KEY=key,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE','no')=='yes',PERMANENT_SESSION_LIFETIME=timedelta(hours=8),MAX_CONTENT_LENGTH=128*1024)
    if test_config:app.config.update(test_config)
    @app.before_request
    def guard():
        g.user=None
        if request.endpoint=='static':return
        session.setdefault('csrf',secrets.token_urlsafe(32))
        if session.get('uid'):
            with db.transaction() as cn:
                g.user=db.one(cn,"""SELECT u.id,u.email,u.full_name,u.student_id,u.teacher_id,u.security_version,
                    r.code role,r.name role_name,
                    CASE WHEN EXISTS(SELECT 1 FROM dbo.Courses dc WHERE dc.group_id=s.group_id AND dc.is_demo=1) THEN 1 ELSE 0 END demo_profile
                    FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id
                    LEFT JOIN dbo.Students s ON s.id=u.student_id LEFT JOIN dbo.Teachers t ON t.id=u.teacher_id
                    WHERE u.id=? AND u.is_active=1 AND u.approval_status='approved' AND (r.code<>'student' OR s.is_active=1)
                    AND (r.code<>'teacher' OR t.is_active=1)""",(session['uid'],))
            if not g.user or session.get('version')!=g.user['security_version']:
                g.user=None;session.clear();session['csrf']=secrets.token_urlsafe(32)
        if request.method=='POST' and not hmac.compare_digest(str(session['csrf']),str(request.form.get('csrf',''))):
            return render_template('error.html',title='Сеанс жаңарды',message='Бетті жаңартып, әрекетті қайталаңыз.'),400
        if not g.user and request.endpoint not in ('web.home','auth.login','auth.register','auth.forgot','auth.reset','static'):
            return redirect(url_for('auth.login'))
    @app.after_request
    def secure(response):
        response.headers['X-Content-Type-Options']='nosniff';response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        if request.endpoint!='static':response.headers['Cache-Control']='no-store'
        return response
    @app.context_processor
    def common():
        def page_url(page):
            args=request.args.to_dict();args.update(request.view_args or {});args['page']=page
            return url_for(request.endpoint,**args)
        return dict(labels=LABELS,csrf=session.get('csrf',''),is_staff=staff(),today=today(),page_url=page_url)
    @app.template_filter('localtime')
    def localtime(v):return v.replace(tzinfo=timezone.utc).astimezone(TZ).strftime('%d.%m.%Y %H:%M') if v else '—'
    @app.template_filter('date')
    def datefmt(v):return v.strftime('%d.%m.%Y') if v else '—'
    @app.errorhandler(ValidationError)
    def invalid(error):return render_template('error.html',title='Деректерді тексеріңіз',message=str(error)),400
    @app.errorhandler(pyodbc.IntegrityError)
    def integrity(error):return render_template('error.html',title='Сақтау мүмкін болмады',message='Бұл дерек бұрын тіркелген немесе басқа жазбалармен байланысқан.'),409
    @app.errorhandler(pyodbc.Error)
    def database(error):
        app.logger.error('SQL operation failed: %s',error.args[0] if error.args else 'unknown')
        return render_template('error.html',title='Деректер қоры қолжетімсіз',message='SQL Server қызметі мен қосылымын тексеріңіз. Өзгеріс сақталмады.'),503
    for code,message in [(403,'Бұл әрекетке рұқсатыңыз жоқ.'),(404,'Жазба немесе бет табылмады.'),(413,'Форма көлемі тым үлкен.'),(500,'Ішкі қате. Әкімшіге хабарласыңыз.')]:
        app.register_error_handler(code,lambda e,code=code,message=message:(render_template('error.html',title=f'Қате {code}',message=message),code))
    from .auth import bp as auth
    from .web import bp as web
    app.register_blueprint(auth);app.register_blueprint(web)
    return app
