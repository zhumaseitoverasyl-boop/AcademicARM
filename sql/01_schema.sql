-- Variant 5: academic debts. Independent database; no other database is changed.
IF DB_ID(N'AcademicARM') IS NULL CREATE DATABASE AcademicARM;
GO
USE AcademicARM;
GO
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID('dbo.Roles','U') IS NULL BEGIN
CREATE TABLE dbo.Roles(id int IDENTITY PRIMARY KEY,code varchar(20) NOT NULL UNIQUE,name nvarchar(80) NOT NULL);
CREATE TABLE dbo.StudentGroups(id int IDENTITY PRIMARY KEY,name nvarchar(40) NOT NULL UNIQUE,program nvarchar(160) NOT NULL,course_year int NOT NULL CHECK(course_year BETWEEN 1 AND 8),is_active bit NOT NULL DEFAULT 1);
CREATE TABLE dbo.Students(id int IDENTITY PRIMARY KEY,full_name nvarchar(150) NOT NULL,student_number nvarchar(40) NULL,group_id int NULL REFERENCES dbo.StudentGroups(id),email nvarchar(160) NOT NULL UNIQUE,phone nvarchar(30) NOT NULL DEFAULT '',status varchar(20) NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','active','graduated')),is_active bit NOT NULL DEFAULT 1,created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
CREATE UNIQUE INDEX UX_Student_Number ON dbo.Students(student_number) WHERE student_number IS NOT NULL;
CREATE TABLE dbo.Teachers(id int IDENTITY PRIMARY KEY,full_name nvarchar(150) NOT NULL,email nvarchar(160) NOT NULL UNIQUE,department nvarchar(150) NOT NULL,is_active bit NOT NULL DEFAULT 1);
CREATE TABLE dbo.Users(id int IDENTITY PRIMARY KEY,email nvarchar(160) NOT NULL UNIQUE,full_name nvarchar(150) NOT NULL,password_hash varchar(255) NOT NULL,role_id int NOT NULL REFERENCES dbo.Roles(id),student_id int NULL REFERENCES dbo.Students(id),teacher_id int NULL REFERENCES dbo.Teachers(id),is_active bit NOT NULL DEFAULT 1,security_version int NOT NULL DEFAULT 1,failed_logins int NOT NULL DEFAULT 0,locked_until datetime2 NULL,created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),CHECK(student_id IS NULL OR teacher_id IS NULL));
CREATE UNIQUE INDEX UX_User_Student ON dbo.Users(student_id) WHERE student_id IS NOT NULL;
CREATE UNIQUE INDEX UX_User_Teacher ON dbo.Users(teacher_id) WHERE teacher_id IS NOT NULL;
CREATE TABLE dbo.Subjects(id int IDENTITY PRIMARY KEY,code nvarchar(30) NOT NULL UNIQUE,name nvarchar(160) NOT NULL,credits decimal(4,1) NOT NULL CHECK(credits>0 AND credits<=30),is_active bit NOT NULL DEFAULT 1);
CREATE TABLE dbo.Courses(id int IDENTITY PRIMARY KEY,subject_id int NOT NULL REFERENCES dbo.Subjects(id),group_id int NOT NULL REFERENCES dbo.StudentGroups(id),teacher_id int NOT NULL REFERENCES dbo.Teachers(id),academic_year nvarchar(9) NOT NULL,semester int NOT NULL CHECK(semester BETWEEN 1 AND 12),pass_score decimal(5,2) NOT NULL DEFAULT 50 CHECK(pass_score>0 AND pass_score<=100),debt_deadline date NOT NULL,is_active bit NOT NULL DEFAULT 1,UNIQUE(subject_id,group_id,academic_year,semester));
CREATE TABLE dbo.ClassSchedules(id int IDENTITY PRIMARY KEY,course_id int NOT NULL REFERENCES dbo.Courses(id),weekday tinyint NOT NULL CHECK(weekday BETWEEN 1 AND 7),starts_at time(0) NOT NULL,ends_at time(0) NOT NULL,room nvarchar(80) NOT NULL,class_type varchar(10) NOT NULL CHECK(class_type IN ('L','P','SRSP')),is_active bit NOT NULL DEFAULT 1,CHECK(ends_at>starts_at),UNIQUE(course_id,weekday,starts_at));
CREATE TABLE dbo.Enrollments(id int IDENTITY PRIMARY KEY,student_id int NOT NULL REFERENCES dbo.Students(id),course_id int NOT NULL REFERENCES dbo.Courses(id),pass_score decimal(5,2) NOT NULL CHECK(pass_score>0 AND pass_score<=100),assessment_status varchar(20) NOT NULL DEFAULT 'pending' CHECK(assessment_status IN ('pending','scored','absent')),initial_score decimal(5,2) NULL CHECK(initial_score BETWEEN 0 AND 100),version int NOT NULL DEFAULT 1,created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),UNIQUE(student_id,course_id),CHECK((assessment_status='scored' AND initial_score IS NOT NULL) OR (assessment_status<>'scored' AND initial_score IS NULL)));
CREATE TABLE dbo.Debts(id int IDENTITY PRIMARY KEY,enrollment_id int NOT NULL UNIQUE REFERENCES dbo.Enrollments(id),reason nvarchar(300) NOT NULL,deadline date NOT NULL,status varchar(20) NOT NULL DEFAULT 'open' CHECK(status IN ('open','scheduled','resolved','cancelled')),resolved_at datetime2 NULL,version int NOT NULL DEFAULT 1,created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
CREATE TABLE dbo.RetakeSessions(id int IDENTITY PRIMARY KEY,course_id int NOT NULL REFERENCES dbo.Courses(id),starts_at datetime2 NOT NULL,ends_at datetime2 NOT NULL,room nvarchar(80) NOT NULL,capacity int NOT NULL CHECK(capacity BETWEEN 1 AND 500),status varchar(20) NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed','cancelled')),created_by int NOT NULL REFERENCES dbo.Users(id),version int NOT NULL DEFAULT 1,CHECK(ends_at>starts_at));
CREATE TABLE dbo.RetakeBookings(id int IDENTITY PRIMARY KEY,debt_id int NOT NULL REFERENCES dbo.Debts(id),session_id int NOT NULL REFERENCES dbo.RetakeSessions(id),status varchar(20) NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled','passed','failed','absent','cancelled')),score decimal(5,2) NULL CHECK(score BETWEEN 0 AND 100),notes nvarchar(500) NOT NULL DEFAULT '',graded_by int NULL REFERENCES dbo.Users(id),graded_at datetime2 NULL,created_by int NOT NULL REFERENCES dbo.Users(id),created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),UNIQUE(debt_id,session_id),CHECK((status IN ('passed','failed') AND score IS NOT NULL AND graded_by IS NOT NULL AND graded_at IS NOT NULL) OR (status IN ('scheduled','cancelled','absent') AND score IS NULL)));
CREATE UNIQUE INDEX UX_Booking_ActiveDebt ON dbo.RetakeBookings(debt_id) WHERE status='scheduled';
CREATE TABLE dbo.DebtEvents(id int IDENTITY PRIMARY KEY,debt_id int NOT NULL REFERENCES dbo.Debts(id),user_id int NOT NULL REFERENCES dbo.Users(id),event nvarchar(300) NOT NULL,created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
CREATE TABLE dbo.AuditLog(id int IDENTITY PRIMARY KEY,user_id int NULL REFERENCES dbo.Users(id),action nvarchar(80) NOT NULL,entity nvarchar(80) NOT NULL,entity_id int NULL,details nvarchar(500) NOT NULL DEFAULT '',created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
CREATE TABLE dbo.RateLimits(id int IDENTITY PRIMARY KEY,bucket_hash char(64) NOT NULL UNIQUE,attempts int NOT NULL CHECK(attempts>0),window_start datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
CREATE TABLE dbo.PasswordResetTokens(id int IDENTITY PRIMARY KEY,user_id int NOT NULL REFERENCES dbo.Users(id),token_hash char(64) NOT NULL UNIQUE,expires_at datetime2 NOT NULL,used_at datetime2 NULL);
CREATE INDEX IX_Debts_StatusDeadline ON dbo.Debts(status,deadline);
CREATE INDEX IX_Enrollment_Student ON dbo.Enrollments(student_id);
CREATE INDEX IX_Session_Time ON dbo.RetakeSessions(starts_at,ends_at);
CREATE INDEX IX_Booking_Session ON dbo.RetakeBookings(session_id,status);
END;
IF OBJECT_ID('dbo.ClassSchedules','U') IS NULL
 CREATE TABLE dbo.ClassSchedules(id int IDENTITY PRIMARY KEY,course_id int NOT NULL REFERENCES dbo.Courses(id),weekday tinyint NOT NULL CHECK(weekday BETWEEN 1 AND 7),starts_at time(0) NOT NULL,ends_at time(0) NOT NULL,room nvarchar(80) NOT NULL,class_type varchar(10) NOT NULL CHECK(class_type IN ('L','P','SRSP')),is_active bit NOT NULL DEFAULT 1,CHECK(ends_at>starts_at),UNIQUE(course_id,weekday,starts_at));
IF NOT EXISTS(SELECT 1 FROM dbo.Roles WHERE code='admin')
 INSERT dbo.Roles(code,name) VALUES ('admin',N'Әкімші'),('coordinator',N'Жауапты қызметкер'),('teacher',N'Оқытушы'),('student',N'Студент');
-- Preserve existing installations; a stream is not an academic student group.
IF COL_LENGTH('dbo.Courses','is_demo') IS NULL
 ALTER TABLE dbo.Courses ADD is_demo bit NOT NULL CONSTRAINT DF_Course_Demo DEFAULT 0;
IF COL_LENGTH('dbo.ClassSchedules','stream_code') IS NULL
 ALTER TABLE dbo.ClassSchedules ADD stream_code nvarchar(80) NOT NULL CONSTRAINT DF_Class_Stream DEFAULT '';
IF COL_LENGTH('dbo.ClassSchedules','teacher_id') IS NULL
 ALTER TABLE dbo.ClassSchedules ADD teacher_id int NULL CONSTRAINT FK_Class_Teacher REFERENCES dbo.Teachers(id);
IF COL_LENGTH('dbo.Users','approval_status') IS NULL
 BEGIN
 ALTER TABLE dbo.Users ADD approval_status varchar(12) NOT NULL CONSTRAINT DF_User_Approval DEFAULT 'approved'
  CONSTRAINT CK_User_Approval CHECK(approval_status IN ('approved','pending','rejected'));
 ALTER TABLE dbo.Users ADD approval_note nvarchar(300) NOT NULL CONSTRAINT DF_User_ApprovalNote DEFAULT '';
 END;
COMMIT;
GO
