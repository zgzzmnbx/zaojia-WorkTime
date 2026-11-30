import base64,copy,io,json,tempfile,threading,unittest
import urllib.error,urllib.request
from http.server import ThreadingHTTPServer
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
from sample_data import investment_demo_state,demo_state
from project_io import import_preview,NS
from server import create_stores,handler_factory
from test_template_system_first import filled_front
from test_business_systems import workbook

class SystemIsolationTests(unittest.TestCase):
    def test_wrong_or_mixed_system_blocks_entire_file_without_mutation(self):
        state=investment_demo_state();before=copy.deepcopy(state)
        for encoded in (filled_front(state),workbook(state,['结算']),workbook(state,['投资审核','结算'])):
            with self.assertRaisesRegex(ValueError,'此模板标注为“结算系统”，当前页面为“投资审核系统”。请下载正确的模板并检查是否上传错误。'):
                import_preview(state,encoded)
        with self.assertRaisesRegex(ValueError,'当前页面为“结算系统”'):
            import_preview(demo_state(),workbook(state,['投资审核']))
        self.assertEqual(state,before)

    def test_matching_system_keeps_quantity_validation(self):
        state=investment_demo_state();raw=base64.b64decode(filled_front(state));out=io.BytesIO()
        with ZipFile(io.BytesIO(raw)) as source,ZipFile(out,'w',ZIP_DEFLATED) as target:
            for item in source.infolist():
                content=source.read(item.filename)
                if item.filename=='xl/worksheets/sheet1.xml':
                    root=ET.fromstring(content)
                    root.find('.//s:c[@r="A3"]/s:v',NS).text='投资审核'
                    root.find('.//s:c[@r="I3"]/s:v',NS).text='错误数量'
                    content=ET.tostring(root)
                target.writestr(item,content)
        result=import_preview(state,base64.b64encode(out.getvalue()).decode())
        self.assertEqual(len(result['rows']),1);self.assertEqual(len(result['errors']),1)
        self.assertTrue(any(issue['field']=='amount' for issue in result['errors'][0]['issues']))

    def test_http_cannot_override_system_even_with_previous_flag(self):
        encoded=filled_front(investment_demo_state())
        with tempfile.TemporaryDirectory() as folder:
            stores=create_stores(folder);before={key:store.read() for key,store in stores.items()}
            server=ThreadingHTTPServer(('127.0.0.1',0),handler_factory(stores))
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                for override in (False,True):
                    request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/investment/demo/import-preview',
                        data=json.dumps(dict(file=encoded,allow_system_override=override)).encode(),
                        headers={'Content-Type':'application/json'})
                    with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
                    self.assertEqual(error.exception.code,400)
                    self.assertIn('请下载正确的模板',json.load(error.exception)['error'])
                self.assertEqual({key:store.read() for key,store in stores.items()},before)
            finally:
                server.shutdown();server.server_close();worker.join()
