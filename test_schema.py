import pathlib
import sqlite3
import unittest

from src.kurallar import dogrulama, kagit_hesapla, parola_gecerli


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        migration = pathlib.Path(__file__).parent / "migrations" / "0001_initial.sql"
        self.db.executescript(migration.read_text())
        self.db.execute("INSERT INTO students(first_name,last_name,number,email,password_hash) VALUES(?,?,?,?,?)",
                        ("Test","Öğrenci","12345","test@example.invalid","fake-hash"))

    def print_job(self,pages,copies,mode):
        sheets=kagit_hesapla(pages,copies,mode)
        return self.db.execute("""INSERT INTO print_jobs(student_id,pages,copies,mode,sheets,created)
                   SELECT id,?,?,?,?,? FROM students WHERE id=? AND quota>=?
                   AND auth_version=? AND attempts<4 RETURNING id""",
                   (pages,copies,mode,sheets,1,1,sheets,1)).fetchone()

    def test_original_rules(self):
        self.assertEqual(dogrulama("12345"),15)
        self.assertEqual(kagit_hesapla(5,2,"C"),6)
        self.assertEqual(kagit_hesapla(5,2,"T"),10)
        self.assertTrue(parola_gecerli("abcd1234"))
        self.assertFalse(parola_gecerli("abcdefgh"))

    def test_atomic_quota(self):
        self.assertIsNotNone(self.print_job(5,2,"C"))
        self.assertIsNotNone(self.print_job(5,2,"T"))
        self.assertIsNone(self.print_job(999,1,"T"))
        self.assertEqual(self.db.execute("SELECT quota FROM students").fetchone()["quota"],14)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM print_jobs").fetchone()[0],2)
        self.assertIsNotNone(self.print_job(14,1,"T"))
        self.assertIsNone(self.print_job(1,1,"T"))

    def test_block(self):
        for attempt in range(4):
            self.db.execute("UPDATE students SET attempts=MIN(attempts+1,4) WHERE id=1")
        self.assertEqual(self.db.execute("SELECT attempts FROM students").fetchone()[0],4)
        self.assertIsNone(self.print_job(1,1,"T"))

    def test_reset_version_invalidates_token_and_sessions(self):
        self.db.execute("INSERT INTO reset_tokens VALUES(?,?,?,?)", ("digest",1,1200,1))
        self.db.execute("INSERT INTO sessions VALUES(?,?,?,?)", ("session",1,1,14400))
        update = """UPDATE students SET password_hash=?, attempts=0, auth_version=auth_version+1
                    WHERE id=? AND auth_version=? AND EXISTS(
                    SELECT 1 FROM reset_tokens WHERE digest=? AND expires>?) RETURNING id"""
        self.assertIsNotNone(self.db.execute(update,("new-hash",1,1,"digest",100)).fetchone())
        self.assertIsNone(self.db.execute(update,("other-hash",1,1,"digest",101)).fetchone())
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM sessions ss JOIN students st ON ss.student_id=st.id AND ss.auth_version=st.auth_version").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT password_hash FROM students WHERE id=1").fetchone()[0],"new-hash")

    def test_expired_reset_token_cannot_change_password(self):
        self.db.execute("INSERT INTO reset_tokens VALUES(?,?,?,?)", ("expired",1,99,1))
        changed = self.db.execute("""UPDATE students SET password_hash=?, auth_version=auth_version+1
                     WHERE id=1 AND auth_version=1 AND EXISTS(
                     SELECT 1 FROM reset_tokens WHERE digest=? AND expires>?) RETURNING id""",
                     ("new-hash","expired",100)).fetchone()
        self.assertIsNone(changed)


if __name__ == "__main__":
    unittest.main()
