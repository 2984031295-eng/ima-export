"""离线验证仓库内的 ima-export，不读取或变更实际账号。"""
import os, sys, tempfile, unittest, stat, json
from pathlib import Path
from unittest.mock import patch
from importlib.util import spec_from_file_location, module_from_spec
script = Path(__file__).resolve().parent.parent/'ima-export/scripts/export.py'

class FirstUse(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {'HOME': temp.name}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        spec = spec_from_file_location('ima_export',script)
        self.app = module_from_spec(spec)
        spec.loader.exec_module(self.app)
        self.assertEqual(self.app.CONFIG,Path(temp.name)/'.config/ima-export/account.json')
        network=patch.object(self.app,'request',side_effect=AssertionError('禁止联网'))
        network.start()
        self.addCleanup(network.stop)

    def test_first_open(self):
        with self.assertRaisesRegex(self.app.Problem,'需要授权'):
            self.app.credentials()

    def test_cancel(self):
        with patch.object(self.app,'ask',side_effect=self.app.Problem('授权已取消')):
            with self.assertRaisesRegex(self.app.Problem,'授权已取消'):
                self.app.setup()
        self.assertFalse(self.app.CONFIG.exists())

    def test_config(self):
        a=self.app
        self.assertEqual(a.parse_config('Client ID：demo\r\nAPI Key: dummy '),('demo','dummy'))
        for bad in ('', '安装提示词', 'API Key: only', 'API Key: ***\nClient ID: demo',
                    'API Key: dummy\nAPI Key: duplicate','API Key: dummy\nClient ID: demo\nextra'):
            with patch.object(a,'ask',return_value=bad),self.assertRaises(a.Problem):
                a.setup()
            self.assertFalse(a.CONFIG.exists())

    def test_rejected(self):
        a=self.app
        with patch.object(a,'ask',return_value='API Key: dummy\nClient ID: demo'),patch.object(a,'request',side_effect=a.Problem('拒绝授权')):
            with self.assertRaisesRegex(a.Problem,'拒绝授权'):
                a.setup()
        self.assertFalse(a.CONFIG.exists())

    def test_authorize_and_reopen(self):
        a=self.app
        with patch.object(a,'ask',return_value='API Key: dummy\nClient ID: demo') as prompts,patch.object(a,'request',return_value={'code':0,'data':{'is_end':True,'info_list':[{'id':'1','name':'演示库'}]}}):
            self.assertEqual(a.setup(),[dict(id='1',name='演示库')])
            prompts.assert_called_once_with()
        self.assertEqual(stat.S_IMODE(a.CONFIG.stat().st_mode),0o600)
        self.assertEqual(a.credentials(),('demo','dummy'))

if __name__=='__main__':
    unittest.main(verbosity=2)
