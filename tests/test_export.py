"""Offline checks. Run with python3 -B verify.py"""
import sys, io, json, tempfile, unittest, contextlib
from pathlib import Path
from unittest.mock import patch
from email.message import Message
base = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(base/'ima-export'/'scripts'))
import export

def api(method, **q):
    if method == 'search_knowledge_base':
        if not q['cursor']:
            return dict(info_list=[dict(id='a',name='甲')],next_cursor='2')
        return dict(info_list=[dict(id='b',name='乙'),dict(id='c',name='丙')],is_end=True)
    if method == 'get_knowledge_list':
        kb=q['knowledge_base_id']
        if q.get('folder_id'):
            return dict(is_end=True,knowledge_list=[
                dict(title='同名.txt',media_id=kb+i) for i in ('1','2')])
        if not q['cursor']:
            return dict(folder_list=[dict(folder_info=dict(folder_id='sub',name='资料'))],next_cursor='2')
        return dict(is_end=True,knowledge_list=[dict(title='笔记',media_type=11,media_id='note'),
            dict(title='根.txt',media_id=kb+'0')])
    assert method=='get_media_info'
    return dict(media_type=13,url_info=dict(url='https://example.myqcloud.com/'+q['media_id']))

def response(req, consume):
    body=req.full_url.split('/')[-1].encode()
    r=io.BytesIO(body)
    r.headers=Message()
    r.headers['Content-Type']='text/plain'
    r.headers['Content-Length']=str(len(body)+(body==b'c1'))
    return consume(r)

class ExportTest(unittest.TestCase):
    def run_export(self,root,*args):
        output=io.StringIO()
        with patch.object(sys,'argv',['export','export','--out',str(root),*args]), \
             patch.object(export,'credentials',return_value=('test','test')), \
             patch.object(export,'client',return_value=api),patch.object(export,'request',response), \
             contextlib.redirect_stdout(output):
            status=export.main()
        result=json.loads(output.getvalue().splitlines()[-1])
        return status, [result[k] for k in ('downloaded','existing','skipped','failed')]

    def test_batch_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            args=['--ref',export.tag('a'),'--ref',export.tag('b'),'--ref',export.tag('a')]
            self.assertEqual(self.run_export(root,*args),(0,[6,0,2,0]))
            self.assertEqual(self.run_export(root,*args),(0,[0,6,2,0]))
            self.assertEqual(len(list(root.iterdir())),2)
            self.assertEqual(len(list(root.glob('*/下载记录-*.txt'))),4)
            for k,name in [('a','甲'),('b','乙')]:
                directory=root/(name+'_'+export.tag(k))
                self.assertEqual(len(list(directory.glob('*/*.txt'))),2)
                for i in '012':
                    uid=k+i
                    p,=directory.rglob('*_'+export.tag(uid)+'.txt')
                    self.assertEqual(p.read_bytes(),uid.encode())

    def test_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(self.run_export(root,'--name','丙'),(2,[2,0,1,1]))
            files=[p for p in root.rglob('*') if p.is_file()]
            self.assertEqual(len(files),3)
            self.assertFalse(any(export.tag('c1') in p.name for p in files))
            self.assertIn('文件为空或不完整',next(root.glob('*/下载记录*')).read_text())

    def test_unknown_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(export.Problem):
                self.run_export(tmp,'--ref','unknown')
            self.assertFalse(list(Path(tmp).iterdir()))

if __name__=='__main__':
    unittest.main(verbosity=2)
