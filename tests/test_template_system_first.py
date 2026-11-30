import base64
import io
import unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
from sample_data import investment_demo_state
from project_io import (selection_template, import_preview, refresh_template, export_import_problems,
                        repair_import_row, NS, person_choice, move_system_column, read_xlsx, validate_import_rows)

TEMPLATE=Path(__file__).resolve().parents[1]/'public/project-hours-template.xlsx'


def filled_front(state):
    raw=selection_template(TEMPLATE.read_bytes(),state); out=io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as source,ZipFile(out,'w',ZIP_DEFLATED) as target:
        for item in source.infolist():
            data=source.read(item.filename)
            if item.filename=='xl/worksheets/sheet1.xml':
                root=ET.fromstring(data)
                values={'B2':person_choice(state['people'][0]),'I2':'8','J2':'工时','K2':'2026-06-01','L2':'2026-06-02',
                        'A3':'结算','B3':person_choice(state['people'][0]),'I3':'8','J3':'工时','K3':'2026-06-01','L3':'2026-06-02'}
                for ref,value in values.items():
                    cell=root.find(f'.//s:c[@r="{ref}"]',NS);cell.clear();cell.attrib.update(r=ref,t='str')
                    ET.SubElement(cell,'{'+NS['s']+'}v').text=value
                data=ET.tostring(root)
            target.writestr(item,data)
    return base64.b64encode(out.getvalue()).decode()


class SystemFirstTemplateTests(unittest.TestCase):
    def test_first_column_formulas_and_validations(self):
        state=investment_demo_state();raw=selection_template(TEMPLATE.read_bytes(),state)
        with ZipFile(io.BytesIO(raw)) as z:
            root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
            self.assertEqual(root.find('.//s:c[@r="A1"]/s:v',NS).text,'所属系统')
            self.assertEqual(root.find('.//s:c[@r="B1"]/s:v',NS).text,'选择人员')
            self.assertEqual(root.find('.//s:c[@r="A2001"]/s:v',NS).text,'投资审核')
            formula=root.find('.//s:c[@r="M2"]/s:f',NS).text
            self.assertIn('$B2',formula);self.assertIn('$G2',formula)
            self.assertIn("'人员选项'!$A:$I,8,FALSE",formula)
            self.assertIsNotNone(root.find('s:dataValidations/s:dataValidation[@sqref="B2:B2001"]',NS))
            self.assertIsNotNone(root.find('s:dataValidations/s:dataValidation[@sqref="A2:A2001"]',NS))
            self.assertEqual(root.find('s:conditionalFormatting',NS).get('sqref'),'C2:H2001')
            back=move_system_column(move_system_column(ET.tostring(root),front=False),front=True)
            self.assertEqual(ET.tostring(ET.fromstring(back)),ET.tostring(root))
        self.assertEqual(import_preview(state,base64.b64encode(raw).decode())['rows'],[])
        refreshed=refresh_template(base64.b64encode(raw).decode(),state)
        with ZipFile(io.BytesIO(refreshed)) as z:
            current=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
            self.assertEqual(current.find('.//s:c[@r="A1"]/s:v',NS).text,'所属系统')
            self.assertEqual(current.find('.//s:c[@r="M2"]/s:f',NS).text,formula)

    def test_mixed_system_import_refresh_and_repair_export(self):
        state=investment_demo_state();encoded=filled_front(state)
        with self.assertRaisesRegex(ValueError,'此模板标注为“结算系统”'):import_preview(state,encoded)
        # Existing problem-row drafts still retain strict per-row repair checks.
        sheet,epoch=read_xlsx(encoded)
        result=validate_import_rows(state,sheet[1:],None,'system_front_dated',epoch)
        self.assertEqual(result['layout'],'system_front_dated')
        self.assertEqual(result['fields'][0]['key'],'business_system')
        self.assertEqual(len(result['rows']),1);self.assertEqual(len(result['errors']),1)
        self.assertEqual(result['rows'][0]['data']['amount'],8)
        self.assertEqual(result['rows'][0]['person_id'],state['people'][0]['id'])
        error=result['errors'][0]
        repaired=repair_import_row(state,dict(layout=result['layout'],row=error['row'],data=error['data'],epoch=False))
        self.assertEqual(repaired['errors'][0]['issues'][0]['field'],'business_system')
        exported=export_import_problems(TEMPLATE.read_bytes(),state,dict(layout=result['layout'],rows=[error['data']]))
        with self.assertRaisesRegex(ValueError,'此模板标注为“结算系统”'):
            import_preview(state,base64.b64encode(exported).decode())
        with self.assertRaisesRegex(ValueError,'不能在'):refresh_template(encoded,state)
        # Correct the error explicitly, then refresh without moving user data or formula lookups.
        error['data']['business_system']='投资审核'
        raw=export_import_problems(TEMPLATE.read_bytes(),state,dict(layout=result['layout'],rows=[error['data']]))
        refreshed=refresh_template(base64.b64encode(raw).decode(),state)
        self.assertEqual(len(import_preview(state,base64.b64encode(refreshed).decode())['rows']),1)
