import uuid
import pytest
from werkzeug.security import check_password_hash
from app import db
from conftest import post, login

PW='Staff-Registration-2026!'

def apply(app, role='coordinator'):
    client=app.test_client()
    client.environ_base['REMOTE_ADDR']='10.4.0.'+str(int(uuid.uuid4().hex[:2],16))
    address=uuid.uuid4().hex+'@example.test'
    client.get('/register?role=staff')
    response=post(client,'/register?role=staff',dict(email=address,full_name='ТЕСТ Қызметкер',
        password=PW,confirm=PW,staff_role=role,role='admin',is_active='1',approval_status='approved'))
    return client,address,response

@pytest.mark.parametrize('role',['coordinator','admin'])
def test_staff_and_admin_requests_require_admin_approval(app,admin,role):
    client,address,response=apply(app,role)
    assert response.status_code==302 and response.location=='/login?staff=1'
    with db.transaction() as cn:
        user=db.one(cn,'SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE email=?',(address,))
        assert user['role']==role and not user['is_active'] and user['approval_status']=='pending'
        assert check_password_hash(user['password_hash'],PW)
        assert user['student_id'] is None and user['teacher_id'] is None
        assert not db.one(cn,'SELECT id FROM dbo.Students WHERE email=?',(address,))
    with client.session_transaction() as s:assert 'uid' not in s
    login_result=login(client,address,PW)
    assert 'әкімшінің растауын күтуде' in login_result.get_data(as_text=True)
    assert client.get('/admin/users').status_code==302
    assert post(admin,f'/admin/users/{user["id"]}/toggle').status_code==400
    assert address in admin.get('/admin/users?status=pending').get_data(as_text=True)
    assert post(admin,f'/admin/users/{user["id"]}/review',dict(decision='approve')).status_code==302
    assert login(client,address,PW).status_code==302
    assert client.get('/assessments').status_code==200
    assert client.get('/admin/users').status_code==(200 if role=='admin' else 403)
    assert post(admin,f'/admin/users/{user["id"]}/review',dict(decision='approve')).status_code==400

def test_staff_rejection_and_permission_checks(app,admin,fresh):
    client,address,_=apply(app)
    with db.transaction() as cn:uid=db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(address,))['id']
    student=app.test_client();login(student,fresh['user']['email'],'Student-Password-2026!')
    assert post(student,f'/admin/users/{uid}/review',dict(decision='approve')).status_code==403
    assert post(admin,f'/admin/users/{uid}/review',dict(decision='reject',note='')).status_code==400
    assert post(admin,f'/admin/users/{uid}/review',dict(decision='reject',note='ТЕСТ деректер расталмады')).status_code==302
    assert 'қабылданбады' in login(client,address,PW).get_data(as_text=True)
    with db.transaction() as cn:
        row=db.one(cn,'SELECT * FROM dbo.Users WHERE id=?',(uid,))
        assert not row['is_active'] and row['approval_status']=='rejected'
        assert row['approval_note']=='ТЕСТ деректер расталмады'

def test_staff_invalid_role_and_password_not_echoed(app):
    client,address,response=apply(app,'teacher')
    assert response.status_code==200
    assert 'Қызметкер рөлін дұрыс таңдаңыз' in response.get_data(as_text=True)
    assert PW not in response.get_data(as_text=True)
    with db.transaction() as cn:assert not db.one(cn,'SELECT id FROM dbo.Users WHERE email=?',(address,))

def test_pending_account_cannot_use_forged_session(app):
    client,address,_=apply(app,'admin')
    with db.transaction() as cn:user=db.one(cn,'SELECT * FROM dbo.Users WHERE email=?',(address,))
    with client.session_transaction() as s:
        s['uid']=user['id'];s['version']=user['security_version']
    assert client.get('/admin/users').status_code==302
