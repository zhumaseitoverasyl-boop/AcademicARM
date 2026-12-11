"""Explicitly requested teaching sample, never official academic results.

Subject/stream/teacher data come from 04_academic_schedule.sql. Dates, rooms,
credits, semester, pass score and initial grades are demonstration settings.
The caller must use db.transaction(True): the whole import is atomic.
"""
from datetime import datetime, time, timedelta
from collections import Counter
from . import db, services
from .core import ValidationError, today

SUBJECTS = ('OYaPG', 'ZIOVPO', 'PPOIS', 'SP', 'SATPR', 'RMPK')
DEBT_SCORES = {'OYaPG': '35', 'PPOIS': '42', 'RMPK': '44'}
SEED_ACTION = 'requested_schedule_demo'


def next_monday():
    date = today()
    return date + timedelta(days=(7 - date.weekday()) % 7 or 7)


def seed_student(cn, student_id, actor, start_date=None):
    if actor['role'] != 'admin':
        raise ValidationError('Демо үлгіні тек әкімші қоса алады.')
    student = db.one(cn, 'SELECT * FROM dbo.Students WHERE id=? AND is_active=1', (student_id,))
    if not student:
        raise ValidationError('Белсенді студент табылмады.')
    # A retry must not overwrite marks, dates, or results subsequently edited by staff.
    if db.one(cn, 'SELECT id FROM dbo.AuditLog WHERE action=? AND entity_id=?', (SEED_ACTION, student_id)):
        return {'created': False, 'student_id': student_id}
    if db.one(cn, 'SELECT id FROM dbo.Enrollments WHERE student_id=?', (student_id,)):
        raise ValidationError('Студенттің оқу нәтижелері бар. Демо үшін оның тобын өзгертуге болмайды.')
    start_date = start_date or next_monday()
    if start_date <= today():
        raise ValidationError('Демо қайта тапсырудың басталу күні болашақта болуы керек.')
    source = db.rows(cn, """SELECT cs.*,s.code,s.id subject_id,c.teacher_id course_teacher_id,
        c.academic_year,c.semester,c.pass_score,g.name source_stream
        FROM dbo.ClassSchedules cs JOIN dbo.Courses c ON c.id=cs.course_id
        JOIN dbo.Subjects s ON s.id=c.subject_id JOIN dbo.StudentGroups g ON g.id=c.group_id
        WHERE s.code IN ('OYaPG','ZIOVPO','PPOIS','SP','SATPR','RMPK')
        AND c.academic_year='2026-2027' AND c.semester=1 AND c.is_demo=0
        AND g.name LIKE s.code+' %' AND cs.is_active=1 AND c.is_active=1
        ORDER BY s.code,cs.class_type""")
    counts = Counter(row['code'] for row in source)
    if counts != Counter({code: 3 for code in SUBJECTS}):
        raise ValidationError('Алты пәннің 18 оқу ағыны қажет. Алдымен пәндер кестесін тексеріңіз.')
    group_id = db.insert(cn, 'StudentGroups', dict(
        name=f'ДЕМО КЕСТЕ {student_id}', program='ДЕМО · суреттердегі пәндер', course_year=2))
    db.update(cn, 'Students', student_id, dict(group_id=group_id, status='active',
        student_number=student['student_number'] or f'DEMO-SCHEDULE-{student_id}'))
    result = {'created': True, 'student_id': student_id, 'courses': 0, 'classes': 0, 'debts': []}
    for code in SUBJECTS:
        classes = [row for row in source if row['code'] == code]
        lecture = next(row for row in classes if row['class_type'] == 'L')
        course_id = db.insert(cn, 'Courses', dict(subject_id=lecture['subject_id'], group_id=group_id,
            teacher_id=lecture['course_teacher_id'], academic_year=lecture['academic_year'],
            semester=lecture['semester'], pass_score=lecture['pass_score'],
            debt_deadline=start_date + timedelta(days=14), is_demo=True))
        result['courses'] += 1
        for row in classes:
            db.insert(cn, 'ClassSchedules', dict(course_id=course_id, weekday=row['weekday'],
                starts_at=row['starts_at'], ends_at=row['ends_at'], room='ДЕМО · ' + row['room'],
                class_type=row['class_type'], stream_code=row['source_stream'],
                teacher_id=row['teacher_id'] or row['course_teacher_id']))
            result['classes'] += 1
        score = DEBT_SCORES.get(code)
        eid = services.assess(cn, dict(student_id=student_id, course_id=course_id,
            assessment_status='scored' if score else 'pending', initial_score=score or ''), actor)
        if score:
            debt = db.one(cn, 'SELECT * FROM dbo.Debts WHERE enrollment_id=?', (eid,))
            db.update(cn, 'Debts', debt['id'], dict(reason='ДЕМО · оқу үлгісі. ' + debt['reason']))
            session_date = start_date + timedelta(days=len(result['debts']))
            session_id = services.plan(cn, dict(course_id=course_id,
                starts_at=datetime.combine(session_date, time(18, 30)).isoformat(timespec='minutes'),
                duration=60, room=f'ДЕМО · қайта тапсыру {student_id}-{code}', capacity=20), actor)
            services.book(cn, debt['id'], session_id, actor)
            services.event(cn, debt['id'], actor['id'],
                'ДЕМО: баға, мерзім және қайта тапсыру уақыты — сынақ деректері; ресми ведомость емес.')
            result['debts'].append({'id': debt['id'], 'code': code, 'session_id': session_id})
    db.audit(cn, actor['id'], SEED_ACTION, 'Students', student_id,
        'Суреттердегі 6 пән, 18 сабақ; 3 демо қарыз және қайта тапсыру. Ресми бағалар емес.')
    return result
