import csv,tempfile,unittest
from pathlib import Path
import metrics as m
class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/'times.csv'
        self.manual=['P1','a'*64,'10','MANUAL','SYNTHETIC','100','5','110','5','1','1','10']
        self.auto=['P1','a'*64,'10','AUTOMATED','SYNTHETIC','30','10','45','1','0','0','20']
    def write(self,rows):
        with self.p.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(m.FIELDS);w.writerows(rows)
    def test_no_data_not_run(self):
        self.write([]);self.assertEqual(m.summarize(self.p)['status'],'NOT RUN')
    def test_pair_difference(self):
        self.write([self.manual,self.auto]);r=m.summarize(self.p)
        self.assertEqual(r['median_paired_difference']['human_active_seconds'],70)
        self.assertEqual(r['median_paired_difference']['maintenance_seconds'],-10)
        self.assertIsNone(r['human_savings'])
    def test_invalid_values_and_pairs(self):
        for index,value in [(1,'b'*64),(2,'11'),(4,'OBSERVED'),(5,'NaN'),(5,'-1'),(6,'999'),(8,'1.2')]:
            with self.subTest(index=index,value=value):
                a=self.auto.copy();a[index]=value;self.write([self.manual,a])
                with self.assertRaises(ValueError):m.summarize(self.p)
        for rows in ([self.manual],[self.manual,self.manual,self.auto]):
            self.write(rows)
            with self.assertRaises(ValueError):m.summarize(self.p)
if __name__=='__main__':unittest.main()
