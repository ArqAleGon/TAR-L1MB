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
 def test_types_and_retry(self):
  a=p.append(self.event())
  event=self.event(eventId='test-partial-00002',reportKind='parcial',reportedQuantity=5,baseVersion=a['seq'])
  b=p.append(event);self.assertEqual(b['executed'],8);self.assertEqual(p.append(event)['executed'],8)
  design=p.BY_ID['row-2']['length']
  c=p.append(self.event(eventId='test-remaining-00003',reportKind='restante',reportedQuantity=design-10,baseVersion=b['seq']))
  self.assertEqual(c['executed'],10);self.assertEqual(c['remaining'],design-10);self.assertEqual(c['designedAtReport'],design)
  with self.assertRaises(ValueError):p.append(self.event(reportKind='totalizado'))
  with self.assertRaises(ValueError):p.append(self.event(reportKind='restante',reportedQuantity=design+1))
 def test_commitments_and_blockers(self):
  event=self.event(commitments='Entregar acta\nResponsable: coordinación',blockers='Pendiente permiso <red>')
  saved=p.append(event)
  self.assertEqual(saved['commitments'],event['commitments']);self.assertEqual(saved['blockers'],event['blockers'])
  self.assertEqual(p.snapshot()['events'][0]['commitments'],event['commitments'])
  self.assertTrue(p.append(event)['deduplicated'])
  with self.assertRaises(p.Conflict):p.append({**event,'blockers':'Cambio no autorizado del evento'})
  for field in ['commitments','blockers']:
   with self.assertRaises(ValueError):p.append(self.event(**{field:'x'*4001}))
 def test_legacy_retry_without_followup_fields(self):
  saved=p.append(self.event())
  legacy={k:v for k,v in saved.items() if k not in ['commitments','blockers','seq']}
  with p.connect() as c:c.execute('UPDATE events SET payload=? WHERE seq=?',(json.dumps(legacy),saved['seq']))
  self.assertTrue(p.append(self.event())['deduplicated'])
 def test_attachment_integrity_and_link(self):
  import attachments_store as store,hashlib
  store.ROOT=Path(tempfile.mkdtemp(prefix='tar-evidence-test-'))
  data=b'Evidencia';sha=hashlib.sha256(data).hexdigest()
  with self.assertRaises(ValueError):store.upload('test-evidence-event','test-evidence-file','prueba.txt',data,'bad')
  meta=store.upload('test-evidence-event','test-evidence-file','prueba.txt',data,sha)
  with self.assertRaises(p.Conflict):p.append(self.event(attachments=[meta]))
  saved=p.append(self.event(eventId='test-evidence-event',attachments=[meta]));self.assertEqual(saved['attachments'][0]['sha256'],sha)
  self.assertEqual(p.append(self.event(eventId='test-evidence-event',attachments=[meta]))['seq'],saved['seq'])
if __name__=='__main__':unittest.main()
