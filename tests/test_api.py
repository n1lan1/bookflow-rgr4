import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app, ROOT, FIELDS

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app)
        cls.baseline=json.loads((ROOT/'data/rgr3_snapshot.json').read_text())
    def test_01_health(self):
        self.assertEqual(self.client.get('/health').json(), {'status':'ok'})
    def test_02_overview(self):
        r=self.client.get('/api/overview');self.assertEqual(r.status_code,200)
        self.assertEqual({k:r.json()[k] for k in ['books','readers','loans','overdue']},self.baseline['overview'])
        self.assertTrue(r.json()['synthetic']);self.assertEqual(r.json()['as_of'],'2026-12-04')
    def test_03_all_ten_reports_match_rgr3(self):
        for key in FIELDS:
            with self.subTest(report=key):
                r=self.client.get('/api/reports/'+key)
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json()['rows'],self.baseline['reports'][key]['rows'])
                self.assertEqual(r.json()['columns'],self.baseline['reports'][key]['columns'])
    def test_04_filter(self):
        r=self.client.get('/api/reports/popular',params={'q':'Monte Cristo'}).json()
        self.assertEqual(r['total'],1);self.assertEqual(r['rows'][0]['id'],1184)
        self.assertEqual(r['rows'][0]['loans'],15)
    def test_05_pagination(self):
        all_rows=self.baseline['reports']['popular']['rows']
        r=self.client.get('/api/reports/popular',params={'limit':2,'offset':3}).json()
        self.assertEqual(r['rows'],all_rows[3:5]);self.assertEqual(r['total'],32)
    def test_06_empty_result(self):
        r=self.client.get('/api/reports/unused').json()
        self.assertEqual(r['rows'],[]);self.assertEqual(r['total'],0)
    def test_07_invalid_query(self):
        for params in [{'limit':0},{'limit':1001},{'offset':-1},{'as_of':'2026-02-30'},{'q':'a'*101}]:
            with self.subTest(params=params):self.assertEqual(self.client.get('/api/reports/popular',params=params).status_code,422)
    def test_08_date_changes_overdue(self):
        r=self.client.get('/api/reports/overdue',params={'as_of':'2020-01-01'}).json()
        self.assertEqual(r['total'],0)
    def test_09_quality(self):
        r=self.client.get('/api/quality').json()
        self.assertEqual(r['violations'],{'duplicates':0,'invalid_dates':0,'orphans':0})
    def test_10_catalog(self):
        rows=self.client.get('/api/reports').json()
        self.assertEqual({r['key'] for r in rows},set(FIELDS))
        self.assertTrue(all(r['role'] and r['decision'] for r in rows))
    def test_11_database_missing_503(self):
        with patch.dict(os.environ,{'BOOKFLOW_DB':str(ROOT/'data/does-not-exist.sqlite3')}):
            for path in ['/health','/api/overview','/api/quality','/api/reports/popular']:
                with self.subTest(path=path):
                    r=self.client.get(path);self.assertEqual(r.status_code,503)
                    self.assertEqual(r.json(),{'detail':'Database unavailable'})
    def test_12_read_only_and_injection(self):
        path=ROOT/'data/bookflow.sqlite3';before=hashlib.sha256(path.read_bytes()).hexdigest()
        r=self.client.get('/api/reports/popular',params={'q':"'; DROP TABLE books; --"})
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()['rows'],[])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),before)
        self.assertEqual(self.client.post('/api/reports/popular',json={}).status_code,405)
        self.assertEqual(self.client.get('/api/reports/not-real').status_code,404)
    def test_13_openapi_typed_models(self):
        spec=self.client.get('/openapi.json').json()
        for key in FIELDS:
            path='/api/reports/'+key;self.assertIn(path,spec['paths'])
            op=spec['paths'][path]['get']
            self.assertTrue({'200','422','503'}<=set(op['responses']))
            self.assertEqual({p['name'] for p in op['parameters']},{'as_of','q','limit','offset'})
        row=spec['components']['schemas']['PopularRow']['properties']
        self.assertEqual(row['loans']['type'],'integer')
    def test_14_dashboard_uses_api_without_snapshot(self):
        r=self.client.get('/');self.assertEqual(r.status_code,200)
        self.assertIn('fetch(path)',r.text);self.assertNotIn('__SNAPSHOT__',r.text)
        self.assertNotIn('"overview":',r.text);self.assertIn('Не вдалося завантажити',r.text)

if __name__=='__main__': unittest.main(verbosity=2)
