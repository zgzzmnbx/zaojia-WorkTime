import base64,copy,io,unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
from sample_data import demo_state
from project_io import (NS,selection_template,import_preview,refresh_template,person_choice,
                        certificate_date_formula,DATED_GRID_FIELDS)
from test_project_io import filled

TEMPLATE=Path(__file__).resolve().parents[1]/'public/project-hours-template.xlsx'


def rewrite_sheet(raw,change):
    out=io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as source,ZipFile(out,'w',ZIP_DEFLATED) as target:
        for item in source.infolist():
            data=source.read(item.filename)
            if item.filename=='xl/worksheets/sheet1.xml':
                root=ET.fromstring(data);change(root);data=ET.tostring(root)
            target.writestr(item,data)
    return out.getvalue()


class ExcelSavedFormulaTests(unittest.TestCase):
    def test_excel_saved_quotes_preserve_three_claims_ignore_blank_rows_and_refresh(self):
        state=demo_state();before=copy.deepcopy(state)
        for front in (True,False):
            raw=selection_template(TEMPLATE.read_bytes(),state,front_system=front)
            def populate(root):
                # Excel removes optional sheet-name quotes and caches display results.
                for cell in root.findall('.//s:sheetData/s:row/s:c',NS):
                    formula=cell.find('s:f',NS)
                    if formula is not None and formula.text:
                        formula.text=formula.text.replace("'人员选项'!",'人员选项!')
                        value=cell.find('s:v',NS)
                        if value is not None:value.text='无需填写'
                records=[dict(A=person_choice(state['people'][0]),H='50',I='工时',J='2026-06-01',K='2026-06-03'),
                         dict(A=person_choice(state['people'][1]),H='7',I='工日',J='2026-06-01',K='2026-06-03'),
                         dict(A='新增人员',B='新增校验人员',C='new-quote-test',D='公式兼容测试单位',E='高级技术人员',
                              F='固定时间段内有效',H='15',I='工日',J='2026-06-01',K='2026-06-03',L='2025-07-01',M='2027-07-31')]
                for number,record in enumerate(records,2):
                    for column,value in record.items():
                        ref=f'{chr(ord(column)+int(front))}{number}'
                        cell=root.find(f'.//s:c[@r="{ref}"]',NS);cell.clear();cell.attrib.update(r=ref,t='str')
                        ET.SubElement(cell,'{'+NS['s']+'}v').text=value
            saved=rewrite_sheet(raw,populate);encoded=base64.b64encode(saved).decode()
            result=import_preview(state,encoded)
            self.assertEqual(result['errors'],[]);self.assertEqual([r['row'] for r in result['rows']],[2,3,4])
            self.assertEqual([r['data']['amount'] for r in result['rows']],[50,7,15])
            self.assertEqual(result['rows'][0]['person_id'],state['people'][0]['id'])
            self.assertEqual(result['rows'][2]['data']['title_to'],'2027-07-31')
            refreshed=refresh_template(encoded,state)
            again=import_preview(state,base64.b64encode(refreshed).decode())
            self.assertEqual(again['rows'],result['rows']);self.assertEqual(again['errors'],[])
            with ZipFile(io.BytesIO(refreshed)) as z:
                sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
                ref='M2' if front else 'L2'
                self.assertIn("'人员选项'!",sheet.find(f'.//s:c[@r="{ref}"]/s:f',NS).text)
        self.assertEqual(state,before)

    def test_unknown_or_changed_certificate_formulas_still_rejected(self):
        state=demo_state();record=dict(person_choice=person_choice(state['people'][0]),amount=8,unit='工时',start='2026-06-01',end='2026-06-02')
        raw=base64.b64decode(filled([record,record,record],fields=DATED_GRID_FIELDS))
        def change(root):
            formulas=['TODAY()',certificate_date_formula(3,8).replace("'人员选项'!","'[other.xlsx]人员选项'!"),
                      certificate_date_formula(4,9).replace("'人员选项'!",'人员选项!')]
            for number,formula in enumerate(formulas,2):
                cell=root.find(f'.//s:c[@r="L{number}"]',NS)
                ET.SubElement(cell,'{'+NS['s']+'}f').text=formula
        result=import_preview(state,base64.b64encode(rewrite_sheet(raw,change)).decode())
        self.assertEqual(result['rows'],[]);self.assertEqual([e['row'] for e in result['errors']],[2,3,4])
        self.assertTrue(all(any(i['field']=='title_from' for i in e['issues']) for e in result['errors']))
