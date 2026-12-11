from datetime import timedelta
import pytest
from app import db, services
from app.core import today, ValidationError
from app.demo_schedule import seed_student
from conftest import login, post


def admin_actor(cn):
    return db.one(cn,"SELECT u.*,r.code role FROM dbo.Users u JOIN dbo.Roles r ON r.id=u.role_id WHERE u.email='qa.admin@example.test'")


def seed(fresh):
    with db.transaction(True) as cn:
        return seed_student(cn, fresh['student_id'], admin_actor(cn),
            today() + timedelta(days=200 + fresh['student_id'] * 4))


def test_personal_schedule_persists_and_repeat_does_not_overwrite(app, fresh):
    created = seed(fresh)
    assert created['courses'] == 6 and created['classes'] == 18 and len(created['debts']) == 3
    with db.transaction() as cn:
        s = db.one(cn, 'SELECT * FROM dbo.Students WHERE id=?', (fresh['student_id'],))
        assert s['group_id'] != fresh['group_id'] and s['status'] == 'active'
        rows = db.rows(cn, services.DEBT_SQL + ' WHERE e.student_id=?', (s['id'],))
        assert len(rows) == 3 and all(r['is_demo'] and r['status'] == 'scheduled' for r in rows)
        assert all(r['reason'].startswith('ДЕМО') for r in rows)
        classes = db.rows(cn, """SELECT cs.stream_code,t.full_name FROM dbo.ClassSchedules cs
            JOIN dbo.Courses c ON c.id=cs.course_id JOIN dbo.Teachers t ON t.id=cs.teacher_id
            WHERE c.group_id=?""", (s['group_id'],))
        assert len(classes) == 18 and len({r['stream_code'] for r in classes}) == 18
        assert next(r['full_name'] for r in classes if r['stream_code']=='SP 123152-2-P') == 'Нұржанова А.Б.'
        assert next(r['full_name'] for r in classes if r['stream_code']=='SATPR 122252-2-P') == 'Сариева А.М.'
        ids = [r['id'] for r in rows]
    assert seed(fresh)['created'] is False
    with db.transaction() as cn:
        assert [r['id'] for r in db.rows(cn, services.DEBT_SQL+' WHERE e.student_id=?',(s['id'],))] == ids


def test_student_sees_all_subjects_and_real_booking_dates(app, fresh):
    result = seed(fresh)
    client = app.test_client(); login(client, fresh['user']['email'], 'Student-Password-2026!')
    timetable = client.get('/timetable').get_data(as_text=True)
    for value in ['18 сабақ көрсетілді','3 пән бойынша қайта тапсыру жоспарланған',
                  'OYaPG 123252-1-L','ZIOVPO 123252-2-P','PPOIS 122252-1-SRSP',
                  'SP 123152-2-P','SATPR 122252-2-P','RMPK 123252-1-L','ДЕМО · оқу үлгісі']:
        assert value in timetable
    filtered = client.get('/timetable?q=OYaPG&day=1').get_data(as_text=True)
    assert '1 сабақ көрсетілді' in filtered
    assert client.get('/timetable?day=9').status_code == 400
    assert 'Іздеу бойынша сабақ табылмады' in client.get('/timetable?q=nonexistent').get_data(as_text=True)
    notifications = client.get('/notifications').get_data(as_text=True)
    for item in result['debts']:
        assert f'/sessions/{item["session_id"]}' in notifications
        assert client.get(f'/sessions/{item["session_id"]}').status_code == 200
    assert '18:30' in notifications


def test_demo_rollback_restores_student_and_all_related_rows(app, fresh, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('Injected booking failure')
    monkeypatch.setattr(services, 'book', fail)
    with pytest.raises(RuntimeError):
        seed(fresh)
    with db.transaction() as cn:
        assert db.one(cn,'SELECT group_id FROM dbo.Students WHERE id=?',(fresh['student_id'],))['group_id']==fresh['group_id']
        assert not db.one(cn,'SELECT id FROM dbo.Enrollments WHERE student_id=?',(fresh['student_id'],))
        assert not db.one(cn,'SELECT id FROM dbo.StudentGroups WHERE name=?',(f'ДЕМО КЕСТЕ {fresh["student_id"]}',))


def test_demo_does_not_replace_existing_results(app, fresh):
    with db.transaction(True) as cn:
        services.assess(cn,dict(fresh,assessment_status='scored',initial_score='80'),admin_actor(cn))
    with pytest.raises(ValidationError, match='оқу нәтижелері бар'):
        seed(fresh)
    with db.transaction() as cn:
        assert db.one(cn,'SELECT initial_score FROM dbo.Enrollments WHERE student_id=?',(fresh['student_id'],))['initial_score']==80


def test_demo_retake_result_updates_student_views(app, admin, fresh):
    result=seed(fresh); first=result['debts'][0]
    with db.transaction(True) as cn:
        bid=db.one(cn,'SELECT id FROM dbo.RetakeBookings WHERE debt_id=?',(first['id'],))['id']
    assert post(admin,f'/bookings/{bid}/grade',dict(outcome='score',score='75')).status_code==400
    with db.transaction(True) as cn:
        cn.execute("UPDATE dbo.RetakeSessions SET starts_at='2025-01-01T10:00:00',ends_at='2025-01-01T11:00:00' WHERE id=?",first['session_id'])
    assert post(admin,f'/bookings/{bid}/grade',dict(outcome='score',score='75',notes='ДЕМО сынақ')).status_code==302
    student=app.test_client();login(student,fresh['user']['email'],'Student-Password-2026!')
    body=student.get('/timetable').get_data(as_text=True)
    assert '2 пән бойынша қайта тапсыру жоспарланған' in body
    assert 'Қарыз өтелді · нәтижені көру' in body
    assert f'/debts/{first["id"]}' not in student.get('/notifications').get_data(as_text=True)
    assert post(student,f'/bookings/{bid}/grade',dict(outcome='score',score='100')).status_code==403
    assert app.test_client().get(f'/debts/{first["id"]}').status_code==302
