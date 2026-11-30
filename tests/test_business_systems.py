import base64
import copy
import io
import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from engine import validate
from sample_data import investment_demo_state, demo_state
from server import Store, Conflict, create_stores, handler_factory
from project_summary import project_summary, project_summaries
from project_io import (selection_template, refresh_template, import_preview,
                        repair_import_row, export_import_problems, NS, person_choice, read_xlsx, validate_import_rows)

TEMPLATE=Path(__file__).resolve().parents[1]/'public/project-hours-template.xlsx'
# Legacy trailing-system templates must continue to import and refresh.
selection_template=partial(selection_template,front_system=False)


def workbook(state, systems):
    raw=selection_template(TEMPLATE.read_bytes(),state)
    out=io.BytesIO(); ns='{'+NS['s']+'}'
    with ZipFile(io.BytesIO(raw)) as source, ZipFile(out,'w',ZIP_DEFLATED) as target:
        for item in source.infolist():
            data=source.read(item.filename)
            if item.filename=='xl/worksheets/sheet1.xml':
                root=ET.fromstring(data)
                for number,system in enumerate(systems,2):
                    for ref,value in [(f'A{number}',person_choice(state['people'][0])),(f'H{number}','8'),
                                      (f'I{number}','工时'),(f'J{number}','2026-06-01'),(f'K{number}','2026-06-02'),(f'N{number}',system)]:
                        cell=root.find(f'.//s:c[@r="{ref}"]',NS)
                        cell.clear(); cell.attrib.update(r=ref,t='str')
                        ET.SubElement(cell,ns+'v').text=value
                data=ET.tostring(root)
            target.writestr(item,data)
    return base64.b64encode(out.getvalue()).decode()


class ProjectSummaryTests(unittest.TestCase):
    def test_demo_examples_and_unit_conversion(self):
        state=validate(investment_demo_state()); before=copy.deepcopy(state)
        a,b,c=project_summaries(state)
        self.assertEqual((a['known_workdays'],a['expected_workdays'],a['difference_workdays']),(45,60,-15))
        self.assertEqual(a['usage_ratio'],.75)
        self.assertEqual((b['known_workdays'],b['difference_workdays'],b['status']),(34,4,'超出预计工时'))
        self.assertIsNone(c['total_workdays']); self.assertIsNone(c['difference_workdays'])
        self.assertEqual(c['status'],'资料待补 / 待核')
        self.assertEqual(sum(p['known_workdays'] for p in a['people']),45)
        self.assertEqual(state,before)

    def test_excluded_pending_duplicates_and_missing_units(self):
        state=investment_demo_state(); project=state['projects'][0]
        extra=copy.deepcopy(state['entries'][0]); extra['id']='confirmed-append'
        state['entries'].append(extra)
        state['entries'][0]['duplicate']='pending'
        state['entries'][1]['duplicate']='duplicate'
        state['entries'][2].update(status='withdrawn',reviewer='测试',review_note='撤回')
        summary=project_summary(state,project)
        self.assertEqual(summary['known_workdays'],40)
        self.assertEqual(summary['status'],'资料待补 / 待核')
        self.assertIn('confirmed-append',summary['included_ids'])
        state['entries'][0]['unit']='人月'
        summary=project_summary(state,project)
        self.assertIsNone(summary['total_workdays']); self.assertEqual(summary['known_workdays'],20)
        project['expected_amount']=10
        self.assertEqual(project_summary(state,project)['status'],'已知申报已超预计')

    def test_budget_zero_missing_hour_units_and_updates(self):
        state=investment_demo_state(); project=state['projects'][0]
        for amount,unit,expected in [(480,'工时',60),(0,'工日',0),(None,'工日',None)]:
            project.update(expected_amount=amount,expected_unit=unit)
            s=project_summary(state,project)
            self.assertEqual(s['expected_workdays'],expected)
            if expected in (0,None): self.assertIsNone(s['usage_ratio'])
        for value in (-1,True,float('inf'),'20'):
            project['expected_amount']=value
            with self.assertRaises(ValueError):validate(state)
        project['expected_amount']=50
        state['entries'][0]['amount']=25
        self.assertEqual(project_summary(state,project)['known_workdays'],50)
        # Missing dates do not invent a period or remove the full declared amount.
        state['entries'][0].update(start='',end='')
        self.assertEqual(project_summary(state,project)['known_workdays'],50)


class BusinessStoreTests(unittest.TestCase):
    def test_legacy_migration_is_backed_up_idempotent_and_preserves_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'ledger.sqlite3'
            store=Store(path,True)
            revision,state=store.read(); state.pop('business_system')
            body=json.dumps(state,ensure_ascii=False)
            with store.connect() as db:
                db.execute('UPDATE current SET body=?',(body,))
                db.execute('UPDATE history SET body=? WHERE revision=0',(body,))
            migrated=Store(path)
            rev,current=migrated.read()
            self.assertEqual(rev,revision+1)
            self.assertEqual({k:v for k,v in current.items() if k!='business_system'},state)
            self.assertEqual(migrated.revision(0),state)
            backups=list((Path(folder)/'backups').glob('*.sqlite3'))
            self.assertEqual(len(backups),1)
            with sqlite3.connect(backups[0]) as db:
                self.assertNotIn('business_system',json.loads(db.execute('SELECT body FROM current').fetchone()[0]))
            db.close()
            self.assertEqual(Store(path).read(),(rev,current))
            self.assertEqual(len(list((Path(folder)/'backups').glob('*.sqlite3'))),1)

    def test_four_stores_same_identity_independent_revisions_and_cross_restore_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            stores=create_stores(folder)
            self.assertEqual(len(stores),4)
            self.assertEqual(stores['investment',False].read()[1]['entries'],[])
            before={key:value.read() for key,value in stores.items()}
            target=stores['investment',False]
            state=copy.deepcopy(before['settlement',True][1])
            for restore in (False,True):
                with self.assertRaisesRegex(ValueError,'所属系统'): target.save(state,0,'测试','误导入',restore=restore)
            state['business_system']='investment'
            target.save(state,0,'测试','投资独立记录')
            with self.assertRaises(Conflict): target.save(state,0,'测试','过期版本')
            for key in before:
                if key!=('investment',False): self.assertEqual(stores[key].read(),before[key])
            self.assertEqual(Store(Path(folder)/'investment-ledger.sqlite3',business_system='investment').read()[0],1)


class BusinessImportTests(unittest.TestCase):
    def test_excel_shared_strings_roundtrip_preserves_system_and_scope_checks(self):
        state=investment_demo_state()
        raw=base64.b64decode(workbook(state,['投资审核']))
        ns='{'+NS['s']+'}'; out=io.BytesIO()
        with ZipFile(io.BytesIO(raw)) as source, ZipFile(out,'w',ZIP_DEFLATED) as target:
            for item in source.infolist():
                data=source.read(item.filename)
                if item.filename=='xl/sharedStrings.xml': continue
                if item.filename=='xl/worksheets/sheet1.xml':
                    # Preserve addresses while converting only scope cells to shared strings.
                    root=ET.fromstring(data)
                    for cell in root.findall('.//s:c',NS):
                        ref=cell.get('r','')
                        if ref.startswith('N'):
                            cell.clear(); cell.attrib.update(r=ref,t='s')
                            ET.SubElement(cell,ns+'v').text='0' if ref=='N1' else '1'
                    data=ET.tostring(root)
                target.writestr(item,data)
            strings=ET.Element(ns+'sst',count='2',uniqueCount='2')
            for value in ('所属系统','投资审核'):
                ET.SubElement(ET.SubElement(strings,ns+'si'),ns+'t').text=value
            target.writestr('xl/sharedStrings.xml',ET.tostring(strings))
        encoded=base64.b64encode(out.getvalue()).decode()
        self.assertEqual(len(import_preview(state,encoded)['rows']),1)
        refreshed=refresh_template(encoded,state)
        self.assertEqual(len(import_preview(state,base64.b64encode(refreshed).decode())['rows']),1)
        with self.assertRaisesRegex(ValueError,'不能在'):refresh_template(encoded,demo_state())

    def test_scope_column_mixed_import_repair_and_problem_export(self):
        state=investment_demo_state(); before=copy.deepcopy(state)
        encoded=workbook(state,['投资审核','结算',''])
        with self.assertRaisesRegex(ValueError,'请下载正确的模板'):import_preview(state,encoded)
        # Legacy stored problem rows remain repairable without bypassing system checks.
        sheet,epoch=read_xlsx(encoded)
        result=validate_import_rows(state,sheet[1:],None,'system_dated',epoch)
        self.assertEqual(result['layout'],'system_dated')
        self.assertEqual(len(result['rows']),1); self.assertEqual(len(result['errors']),2)
        self.assertEqual(result['errors'][0]['issues'][0]['field'],'business_system')
        problem=result['errors'][0]
        repaired=repair_import_row(state,dict(layout=result['layout'],row=problem['row'],data=problem['data'],epoch=result['epoch']))
        self.assertFalse(repaired['rows'])
        payload=dict(layout=result['layout'],rows=[problem['data']])
        exported=export_import_problems(TEMPLATE.read_bytes(),state,payload)
        with self.assertRaisesRegex(ValueError,'此模板标注为“结算系统”'):
            import_preview(state,base64.b64encode(exported).decode())
        with self.assertRaisesRegex(ValueError,'不能在'): refresh_template(encoded,state)
        self.assertEqual(state,before)

    def test_new_empty_templates_and_refresh_keep_scope_and_certificate_formulas(self):
        for state,label in [(demo_state(),'结算'),(investment_demo_state(),'投资审核')]:
            raw=selection_template(TEMPLATE.read_bytes(),state)
            for candidate in (raw,refresh_template(base64.b64encode(raw).decode(),state)):
                with ZipFile(io.BytesIO(candidate)) as z:
                    sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
                    self.assertEqual(sheet.find('.//s:c[@r="N1"]/s:v',NS).text,'所属系统')
                    self.assertEqual(sheet.find('.//s:c[@r="N2001"]/s:v',NS).text,label)
                    self.assertIsNotNone(sheet.find('.//s:c[@r="L2"]/s:f',NS))
                result=import_preview(state,base64.b64encode(candidate).decode())
                self.assertEqual(result['rows'],[])
                self.assertEqual(len(result['errors']),1)


class BusinessHttpTests(unittest.TestCase):
    def test_switching_writes_backups_and_scoped_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            stores=create_stores(folder); before={key:store.read() for key,store in stores.items()}
            server=ThreadingHTTPServer(('127.0.0.1',0),handler_factory(stores))
            worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                for prefix,key in [('/api',('settlement',False)),('/api/demo',('settlement',True)),
                                   ('/api/investment',('investment',False)),('/api/investment/demo',('investment',True))]:
                    with urllib.request.urlopen(base+prefix+'/state') as response: data=json.load(response)
                    self.assertEqual(data['state']['business_system'],key[0])
                    self.assertEqual(data['project_summaries'],project_summaries(before[key][1]))
                    with urllib.request.urlopen(base+prefix+'/backup') as response:
                        self.assertEqual(json.load(response)['state']['business_system'],key[0])
                    with urllib.request.urlopen(base+prefix+'/export') as response:
                        self.assertIn('所属系统',response.read().decode('utf-8-sig'))
                payload=dict(state=before['settlement',True][1],revision=0,actor='测试',action='误跨系统恢复')
                request=urllib.request.Request(base+'/api/investment/demo/restore',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
                with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
                self.assertEqual(error.exception.code,400)
                for key,store in stores.items():self.assertEqual(store.read(),before[key])
            finally:
                server.shutdown(); server.server_close(); worker.join()


if __name__=='__main__':unittest.main()
