import copy,tempfile,unittest
from pathlib import Path
from engine import validate
from sample_data import demo_state
from server import Store


class DuplicateFeedbackTests(unittest.TestCase):
    def test_duplicate_project_code_names_both_projects_and_failed_save_is_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'demo.sqlite3',True);revision,original=store.read()
            state=copy.deepcopy(original);previous=state['projects'][0]
            state['projects'].append(dict(previous,id='duplicate-project',code=' '+previous['code']+' ',name='新建重复项目'))
            with self.assertRaises(ValueError) as error:store.save(state,revision,'测试','重复编号')
            message=str(error.exception)
            for detail in ('项目编号',previous['code'],previous['name'],'新建重复项目','录入 / 导入'):
                self.assertIn(detail,message)
            self.assertNotIn('同单位工号',message);self.assertEqual(store.read(),(revision,original))

    def test_duplicate_person_names_unit_code_and_both_people(self):
        state=demo_state();previous=state['people'][0]
        state['people'].append(dict(previous,id='duplicate-person',company=' '+previous['company']+' ',code=' '+previous['code']+' ',name='另一位人员'))
        with self.assertRaises(ValueError) as error:validate(state)
        message=str(error.exception)
        for detail in ('人员同单位工号',previous['company'],previous['code'],previous['name'],'另一位人员'):
            self.assertIn(detail,message)
        self.assertNotIn('项目编号',message)

    def test_same_project_name_and_different_units_same_person_code_remain_allowed(self):
        state=demo_state();previous=state['projects'][0]
        state['projects'].append(dict(previous,id='same-name-project',code='a-new-code'))
        previous=state['people'][0]
        state['people'].append(dict(previous,id='same-code-person',company='其他独立单位'))
        self.assertIs(validate(state),state)
