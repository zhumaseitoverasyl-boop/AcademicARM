USE AcademicARM;
GO
SELECT COUNT(*) AS Tables FROM sys.tables;
SELECT COUNT(*) AS ForeignKeys FROM sys.foreign_keys;
SELECT COUNT(*) AS MissingDebts FROM dbo.Enrollments e LEFT JOIN dbo.Debts d ON d.enrollment_id=e.id WHERE (e.assessment_status='absent' OR e.initial_score<e.pass_score) AND d.id IS NULL;
SELECT COUNT(*) AS InvalidScheduledStates FROM dbo.Debts d WHERE (d.status='scheduled' AND NOT EXISTS(SELECT 1 FROM dbo.RetakeBookings b WHERE b.debt_id=d.id AND b.status='scheduled')) OR (d.status<>'scheduled' AND EXISTS(SELECT 1 FROM dbo.RetakeBookings b WHERE b.debt_id=d.id AND b.status='scheduled'));
SELECT COUNT(*) AS OverbookedSessions FROM dbo.RetakeSessions s WHERE (SELECT COUNT(*) FROM dbo.RetakeBookings b WHERE b.session_id=s.id AND b.status<>'cancelled')>s.capacity;
SELECT COUNT(*) AS InvalidPasswords FROM dbo.Users WHERE password_hash NOT LIKE 'scrypt:%';
SELECT COUNT(*) AS InvalidResults FROM dbo.RetakeBookings b JOIN dbo.Debts d ON d.id=b.debt_id JOIN dbo.Enrollments e ON e.id=d.enrollment_id WHERE (b.status='passed' AND b.score<e.pass_score) OR (b.status='failed' AND b.score>=e.pass_score);
SELECT code,name FROM dbo.Roles;
GO
