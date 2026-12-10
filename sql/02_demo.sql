USE AcademicARM;
GO
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS(SELECT 1 FROM dbo.StudentGroups WHERE name=N'ДЕМО ИС-24А1')
BEGIN
INSERT dbo.StudentGroups(name,program,course_year) VALUES (N'ДЕМО ИС-24А1',N'ДЕМО Ақпараттық жүйелер',2),(N'ДЕМО ИС-23Б1',N'ДЕМО Ақпараттық жүйелер',3);
INSERT dbo.Teachers(full_name,email,department) VALUES (N'ДЕМО Оқытушы Бір','teacher.one@example.test',N'Ақпараттық технологиялар'),(N'ДЕМО Оқытушы Екі','teacher.two@example.test',N'Математика');
INSERT dbo.Subjects(code,name,credits) VALUES ('DEMO-DB',N'ДЕМО Деректер қоры',5),('DEMO-PY',N'ДЕМО Бағдарламалау',6),('DEMO-MATH',N'ДЕМО Дискретті математика',4);
DECLARE @g int=(SELECT id FROM dbo.StudentGroups WHERE name=N'ДЕМО ИС-24А1');
INSERT dbo.Students(full_name,student_number,group_id,email,phone,status) VALUES
(N'ДЕМО Студент Бір','DEMO-001',@g,'student.one@example.test','+7 000 000 00 01','active'),
(N'ДЕМО Студент Екі','DEMO-002',@g,'student.two@example.test','+7 000 000 00 02','active'),
(N'ДЕМО Студент Үш','DEMO-003',@g,'student.three@example.test','+7 000 000 00 03','active');
INSERT dbo.Courses(subject_id,group_id,teacher_id,academic_year,semester,pass_score,debt_deadline)
SELECT s.id,@g,(SELECT MIN(id) FROM dbo.Teachers),'2026-2027',3,50,DATEADD(day,30,CAST(DATEADD(hour,5,SYSUTCDATETIME()) AS date)) FROM dbo.Subjects s WHERE s.code LIKE 'DEMO-%';
END;
COMMIT;
GO
