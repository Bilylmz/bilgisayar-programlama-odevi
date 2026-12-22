CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  number TEXT NOT NULL UNIQUE,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  quota INTEGER NOT NULL DEFAULT 30 CHECK(quota BETWEEN 0 AND 30),
  attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 4),
  auth_version INTEGER NOT NULL DEFAULT 1,
  last_reset INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE sessions (
  digest TEXT PRIMARY KEY,
  student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  auth_version INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
CREATE INDEX sessions_student ON sessions(student_id);

CREATE TABLE print_jobs (
  id INTEGER PRIMARY KEY,
  student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  pages INTEGER NOT NULL CHECK(pages > 0),
  copies INTEGER NOT NULL CHECK(copies > 0),
  mode TEXT NOT NULL CHECK(mode IN ('T','C')),
  sheets INTEGER NOT NULL CHECK(sheets > 0),
  created INTEGER NOT NULL
);
CREATE INDEX jobs_student ON print_jobs(student_id,id);

CREATE TRIGGER consume_quota AFTER INSERT ON print_jobs BEGIN
  UPDATE students SET quota=quota-NEW.sheets WHERE id=NEW.student_id;
END;

CREATE TABLE reset_tokens (
  digest TEXT PRIMARY KEY,
  student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL,
  version INTEGER NOT NULL
);
CREATE INDEX reset_student ON reset_tokens(student_id);

CREATE TABLE throttle (
  key TEXT PRIMARY KEY,
  until INTEGER NOT NULL,
  count INTEGER NOT NULL
);
