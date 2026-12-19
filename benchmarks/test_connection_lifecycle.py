"""Hold strong references so CPython refcount/GC cannot hide leaked handles."""
import sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import benchmark as b
from test_differential_execution import snapshot

class ConnectionLifecycle(unittest.TestCase):
    def test_all_readers_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'db.sqlite'
            h=Path(tmp)/'history.csv'
            b.write_csv(h,b.fixture(10)[0]); b.workflow.init(db,h)
            real=sqlite3.connect; opened=[]
            def track(*args,**kwargs):
                c=real(*args,**kwargs);opened.append(c);return c
            try:
                with patch('sqlite3.connect',side_effect=track):
                    b.data_snapshot(db);b.audit_counts(db);snapshot(db)
                self.assertEqual(len(opened),4)
                for c in opened:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        c.execute('SELECT 1')
            finally:
                for c in opened:c.close()
if __name__=='__main__':unittest.main()
