"""Keep explicit ownership of SQLite connections on every exit path."""
import sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from pipeline import read_csv,run
ROOT=Path(__file__).resolve().parents[1]
H=read_csv(ROOT/'data/history.csv')
C=read_csv(ROOT/'data/current.csv')
BAD=read_csv(ROOT/'data/conflict.csv')
class PortabilityTest(unittest.TestCase):
    def check_closed(self, fn):
        real_connect=sqlite3.connect
        opened=[]
        def track(*a,**kw):
            conn=real_connect(*a,**kw);opened.append(conn);return conn
        try:
            with patch('pipeline.sqlite3.connect',side_effect=track):
                fn()
            self.assertTrue(opened)
            for conn in opened:
                with self.assertRaisesRegex(sqlite3.ProgrammingError,'closed'):
                    conn.execute('SELECT 1')
        finally:
            # Release captured connections even if the regression test fails.
            for conn in opened:conn.close()
    def test_close_ready_and_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'mock.db'
            def action():
                self.assertEqual(run(db,C,H,True)['posted'],3)
                self.assertEqual(run(db,C,commit=True)['posted'],0)
            self.check_closed(action)
    def test_close_hold(self):
        with tempfile.TemporaryDirectory() as d:
            self.check_closed(lambda:self.assertEqual(run(Path(d)/'mock.db',BAD,H,True)['status'],'HOLD'))
    def test_close_exception(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'mock.db';run(db,[],H)
            def action():
                with self.assertRaises(ValueError):run(db,C,H,True)
            self.check_closed(action)
            self.assertEqual(run(db,[])['ledger_count'],2)
if __name__=='__main__':unittest.main()
