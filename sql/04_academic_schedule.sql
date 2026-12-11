USE AcademicARM;
GO
SET XACT_ABORT ON;
BEGIN TRANSACTION;

DECLARE @Teachers TABLE(email nvarchar(160),full_name nvarchar(150),department nvarchar(150));
INSERT @Teachers VALUES
('qaiypov.ek@academicarm.invalid',N'Қайупов Е.К.',N'Бағдарламалау'),
('zharaskhan.nz@academicarm.invalid',N'Жарасхан Н.Ж.',N'Ақпараттық қауіпсіздік'),
('musaif.m@academicarm.invalid',N'Мусайф М.',N'Ақпараттық жүйелер'),
('tashtai.ba@academicarm.invalid',N'Таштай Б.А.',N'Желілік технологиялар'),
('nurzhanova.ab@academicarm.invalid',N'Нұржанова А.Б.',N'Желілік технологиялар'),
('tasbolatuly.n@academicarm.invalid',N'Тасболатұлы Н.',N'Жүйелік талдау'),
('sarieva.am@academicarm.invalid',N'Сариева А.М.',N'Жүйелік талдау'),
('sultangazieva.an@academicarm.invalid',N'Сұлтангазиева А.Н.',N'Мобильді әзірлеу');

INSERT dbo.Teachers(full_name,email,department)
SELECT t.full_name,t.email,t.department FROM @Teachers t
WHERE NOT EXISTS(SELECT 1 FROM dbo.Teachers x WHERE x.email=t.email);
-- Correct only the earlier transcription, preserving any user-edited names.
UPDATE dbo.Teachers SET full_name=N'Қайупов Е.К.'
 WHERE email='qaiypov.ek@academicarm.invalid' AND full_name=N'Қайыпов Е.К.';
UPDATE dbo.Teachers SET full_name=N'Мусайф М.'
 WHERE email='musaif.m@academicarm.invalid' AND full_name=N'Мусаиф М.';

DECLARE @Subjects TABLE(code nvarchar(30),name nvarchar(160),credits decimal(4,1));
INSERT @Subjects VALUES
('OYaPG',N'Go программалау тілінің негіздері',5),
('ZIOVPO',N'Ақпаратты зиянды бағдарламалық жасақтамадан қорғау',5),
('PPOIS',N'Ақпараттық жүйелердің қолданбалы бағдарламалық жасақтамасы',5),
('SP',N'Желілік бағдарламалау',5),
('SATPR',N'Жүйелік талдау және шешім қабылдау теориясы',5),
('RMPK',N'Мобильді қосымшаларды Kotlin әзірлеу',5);

INSERT dbo.Subjects(code,name,credits)
SELECT s.code,s.name,s.credits FROM @Subjects s
WHERE NOT EXISTS(SELECT 1 FROM dbo.Subjects x WHERE x.code=s.code);

DECLARE @Sections TABLE(subject_code nvarchar(30),group_name nvarchar(40),teacher_email nvarchar(160),
    program nvarchar(160),weekday tinyint,starts_at time(0),ends_at time(0),room nvarchar(80),class_type varchar(10));
INSERT @Sections VALUES
('OYaPG',N'OYaPG 123252-1-L','qaiypov.ek@academicarm.invalid',N'Оқыту және бағдарламалау',1,'09:00','10:30',N'204-аудитория','L'),
('OYaPG',N'OYaPG 123252-1-SRSP','qaiypov.ek@academicarm.invalid',N'Оқыту және бағдарламалау',2,'11:00','12:30',N'204-аудитория','SRSP'),
('OYaPG',N'OYaPG 123252-2-P','qaiypov.ek@academicarm.invalid',N'Оқыту және бағдарламалау',3,'14:00','15:30',N'305-зертхана','P'),
('ZIOVPO',N'ZIOVPO 123252-1-L','zharaskhan.nz@academicarm.invalid',N'Ақпараттық қауіпсіздік',1,'10:50','12:20',N'216-аудитория','L'),
('ZIOVPO',N'ZIOVPO 123252-1-SRSP','zharaskhan.nz@academicarm.invalid',N'Ақпараттық қауіпсіздік',4,'09:00','10:30',N'216-аудитория','SRSP'),
('ZIOVPO',N'ZIOVPO 123252-2-P','zharaskhan.nz@academicarm.invalid',N'Ақпараттық қауіпсіздік',5,'13:00','14:30',N'307-зертхана','P'),
('PPOIS',N'PPOIS 122252-1-L','musaif.m@academicarm.invalid',N'Ақпараттық жүйелер',2,'09:00','10:30',N'202-аудитория','L'),
('PPOIS',N'PPOIS 122252-1-SRSP','musaif.m@academicarm.invalid',N'Ақпараттық жүйелер',3,'11:00','12:30',N'202-аудитория','SRSP'),
('PPOIS',N'PPOIS 122252-2-P','musaif.m@academicarm.invalid',N'Ақпараттық жүйелер',4,'14:00','15:30',N'304-зертхана','P'),
('SP',N'SP 123152-1-L','tashtai.ba@academicarm.invalid',N'Желілік технологиялар',1,'15:00','16:30',N'205-аудитория','L'),
('SP',N'SP 123152-1-SRSP','tashtai.ba@academicarm.invalid',N'Желілік технологиялар',5,'09:00','10:30',N'205-аудитория','SRSP'),
('SP',N'SP 123152-2-P','nurzhanova.ab@academicarm.invalid',N'Желілік технологиялар',2,'15:00','16:30',N'308-зертхана','P'),
('SATPR',N'SATPR 122252-1-L','tasbolatuly.n@academicarm.invalid',N'Жүйелік талдау',1,'13:00','14:30',N'206-аудитория','L'),
('SATPR',N'SATPR 122252-1-SRSP','tasbolatuly.n@academicarm.invalid',N'Жүйелік талдау',4,'11:00','12:30',N'206-аудитория','SRSP'),
('SATPR',N'SATPR 122252-2-P','sarieva.am@academicarm.invalid',N'Жүйелік талдау',3,'16:00','17:30',N'306-зертхана','P'),
('RMPK',N'RMPK 123252-1-L','sultangazieva.an@academicarm.invalid',N'Мобильді әзірлеу',2,'13:00','14:30',N'207-аудитория','L'),
('RMPK',N'RMPK 123252-1-SRSP','sultangazieva.an@academicarm.invalid',N'Мобильді әзірлеу',3,'09:00','10:30',N'207-аудитория','SRSP'),
('RMPK',N'RMPK 123252-2-P','sultangazieva.an@academicarm.invalid',N'Мобильді әзірлеу',5,'15:00','16:30',N'309-зертхана','P');

INSERT dbo.StudentGroups(name,program,course_year)
SELECT DISTINCT s.group_name,s.program,2 FROM @Sections s
WHERE NOT EXISTS(SELECT 1 FROM dbo.StudentGroups g WHERE g.name=s.group_name);

INSERT dbo.Courses(subject_id,group_id,teacher_id,academic_year,semester,pass_score,debt_deadline)
SELECT sub.id,g.id,t.id,'2026-2027',1,50,DATEADD(day,30,CAST(DATEADD(hour,5,SYSUTCDATETIME()) AS date))
FROM @Sections s
JOIN dbo.Subjects sub ON sub.code=s.subject_code
JOIN dbo.StudentGroups g ON g.name=s.group_name
JOIN dbo.Teachers t ON t.email=s.teacher_email
WHERE NOT EXISTS(SELECT 1 FROM dbo.Courses c WHERE c.subject_id=sub.id AND c.group_id=g.id AND c.academic_year='2026-2027' AND c.semester=1);

INSERT dbo.ClassSchedules(course_id,weekday,starts_at,ends_at,room,class_type)
SELECT c.id,s.weekday,s.starts_at,s.ends_at,s.room,s.class_type
FROM @Sections s
JOIN dbo.Subjects sub ON sub.code=s.subject_code
JOIN dbo.StudentGroups g ON g.name=s.group_name
JOIN dbo.Courses c ON c.subject_id=sub.id AND c.group_id=g.id AND c.academic_year='2026-2027' AND c.semester=1
WHERE NOT EXISTS(SELECT 1 FROM dbo.ClassSchedules cs WHERE cs.course_id=c.id AND cs.weekday=s.weekday AND cs.starts_at=s.starts_at);

COMMIT;
GO
