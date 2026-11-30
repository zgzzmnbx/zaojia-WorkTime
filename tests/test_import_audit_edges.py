import base64,copy,unittest
from xml.etree import ElementTree as ET
from project_io import NS,import_preview,certificate_date_formula,DATED_GRID_FIELDS,IMPORT_LAYOUTS
from sample_data import demo_state
from test_project_io import filled
from test_excel_saved_formulas import rewrite_sheet


class ImportAuditEdgeTests(unittest.TestCase):
    def test_shared_date_followers_require_known_master_same_column_and_range(self):
        state=demo_state()
        person=state['people'][0]
        choice=f'{person["name"]} · {person["company"]} · {person["code"]}'
        record=dict(person_choice=choice,amount=8,unit='工时',start='2026-06-01',end='2026-06-02',business_system='结算')
        for front in (False,True):
            fields=IMPORT_LAYOUTS['system_front_dated'] if front else DATED_GRID_FIELDS
            raw=base64.b64decode(filled([record,record],fields=fields))
            column='M' if front else 'L'
            for case in ('known','unknown','orphan','outside','wrong-column'):
                def share(root):
                    formula=certificate_date_formula(2,8).replace("'人员选项'!",'人员选项!')
                    if front:formula=formula.replace('$A2','$B2').replace('$F2','$G2')
                    if case=='unknown':formula='TODAY()'
                    first=root.find(f'.//s:c[@r="{column}2"]',NS)
                    anchor=ET.SubElement(first,'{'+NS['s']+'}f',t='shared',si='7',ref=f'{column}2:{column}{2 if case=="outside" else 3}')
                    anchor.text=formula
                    follower_column=chr(ord(column)+1) if case=='wrong-column' else column
                    follower=root.find(f'.//s:c[@r="{follower_column}3"]',NS)
                    ET.SubElement(follower,'{'+NS['s']+'}f',t='shared',si='8' if case=='orphan' else '7')
                result=import_preview(state,base64.b64encode(rewrite_sheet(raw,share)).decode())
                with self.subTest(front=front,case=case):
                    if case=='known':
                        self.assertEqual([r['row'] for r in result['rows']],[2,3]);self.assertEqual(result['errors'],[])
                    elif case=='unknown':
                        self.assertEqual(result['rows'],[]);self.assertEqual([e['row'] for e in result['errors']],[2,3])
                    else:
                        self.assertEqual([r['row'] for r in result['rows']],[2]);self.assertEqual([e['row'] for e in result['errors']],[3])

    def test_roster_choice_outer_whitespace_still_resolves_exact_existing_person(self):
        state=demo_state();person=state['people'][0]
        person.update(name=' '+person['name'],company=' '+person['company']+' ',code=person['code']+' ')
        before=copy.deepcopy(state)
        # Older downloaded templates can retain these outer spaces in their label.
        old_choice=f'{person["name"]} · {person["company"]} · {person["code"]}'
        record=dict(person_choice=old_choice,amount=8,unit='工时',start='2026-06-01',end='2026-06-02')
        result=import_preview(state,filled([record],fields=DATED_GRID_FIELDS))
        self.assertEqual(result['errors'],[]);self.assertEqual(result['rows'][0]['person_id'],person['id'])
        self.assertEqual(state,before)

    def test_existing_new_person_feedback_names_identity_and_correct_column(self):
        state=demo_state();person=state['people'][0]
        record=dict(person_choice='新增人员',name=person['name'],company=person['company'],code=person['code'],
                    title='技术专家',validity='长期有效',amount=8,unit='工时',start='2026-06-01',end='2026-06-02',business_system='结算')
        for fields in (DATED_GRID_FIELDS,IMPORT_LAYOUTS['system_front_dated']):
            result=import_preview(state,filled([record],fields=fields))
            self.assertEqual(result['rows'],[]);self.assertEqual(len(result['errors']),1)
            message=result['errors'][0]['message']
            for detail in (person['name'],person['company'],person['code'],'“选择人员”列'):
                self.assertIn(detail,message)
            self.assertNotIn('第一列',message)
