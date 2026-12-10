import unittest,tempfile,os,json
from pathlib import Path
os.environ['TAR_PROGRESS_DB']=str(Path(tempfile.mkdtemp(prefix='tar-tests-'))/'progress.sqlite3')
import progress_store as p
class ProgressTest(unittest.TestCase):
 def setUp(self):
  with p.connect() as c:c.execute('DELETE FROM events');c.execute('DELETE FROM settings')
  p.configure({'baselineDate':'2026-08-31','author':'Test'})
 def event(self,**kw):return {'eventId':'test-event-00001','activityId':'row-2','date':'2026-09-01','executed':3,'author':'QA','baseVersion':0,'sourceHash':p.HASH,**kw}
 def test_deduplication_and_conflict(self):
  a=p.append(self.event());b=p.append(self.event());self.assertEqual(a['seq'],b['seq']);self.assertEqual(len(p.snapshot()['events']),1)
  with self.assertRaises(p.Conflict):p.append(self.event(eventId='test-event-00002'))
  c=p.append(self.event(eventId='test-event-00002',baseVersion=a['seq'],executed=5));self.assertEqual(c['delta'],2)
 def test_correction_and_date(self):
  a=p.append(self.event())
  with self.assertRaises(ValueError):p.append(self.event(eventId='test-event-00003',baseVersion=a['seq'],executed=1))
  corrected=p.append(self.event(eventId='test-event-00003',baseVersion=a['seq'],executed=1,note='Corrección documentada'));self.assertEqual(corrected['delta'],-2)
  with self.assertRaises(ValueError):p.append(self.event(date='2026-08-30'))
 def test_no_quantity_or_non_finite(self):
  for args in [{'activityId':'row-4'},{'executed':float('nan')},{'executed':-1}]:
   with self.assertRaises(ValueError):p.append(self.event(**args))
 def test_default_cutoff_without_settings(self):
  with p.connect() as c:c.execute('DELETE FROM settings')
  with self.assertRaises(ValueError):p.append(self.event(date='2026-08-30'))
if __name__=='__main__':unittest.main()
