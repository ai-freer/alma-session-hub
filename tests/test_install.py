from pathlib import Path
import os,sys,subprocess,tempfile,unittest,json
ROOT=Path(__file__).resolve().parents[1]
class Package(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name).resolve()
        self.plugin=self.home/'.config/alma/plugins/alma-session-hub'
        self.skill=self.home/'.config/alma/skills/alma-session-hub'
    def cli(self,action,ok=True):
        result=subprocess.run([sys.executable,'-B',str(ROOT/'install.py'),action],
            env={'HOME':str(self.home),'PATH':'/usr/bin:/bin'},capture_output=True)
        self.assertEqual(result.returncode==0,ok,result.stderr)
    def test_install(self):
        self.cli('install')
        self.assertEqual(json.loads((self.plugin/'manifest.json').read_text())['id'],self.plugin.name)
        self.assertEqual({p.name for p in self.plugin.iterdir()},{'main.mjs','panel.html','manifest.json','inventory.py','LICENSE'})
        license_text=(ROOT/'LICENSE').read_bytes()
        self.assertIn(b'SPDX-License-Identifier: LicenseRef-MITNC-1.0',license_text)
        for target in (self.plugin,self.skill):
            self.assertEqual((target/'LICENSE').read_bytes(),license_text)
        skill=(self.skill/'SKILL.md').read_text()
        for s in ['plugin--alma-session-hub--find','Thread','Herdr','不发送','归档']:
            self.assertIn(s,skill)
        self.cli('install')
        self.cli('uninstall')
        self.assertFalse(self.plugin.exists() or self.skill.exists())
    def test_edit(self):
        self.cli('install')
        p=self.skill/'SKILL.md'
        p.write_text('custom')
        self.cli('install',False)
        self.cli('uninstall',False)
        self.assertTrue(self.plugin.exists())
        self.assertEqual(p.read_text(),'custom')
    def test_existing(self):
        self.skill.mkdir(parents=True)
        self.cli('install',False)
        self.assertFalse(self.plugin.exists())
    def test_symlink(self):
        self.plugin.parent.mkdir(parents=True)
        self.plugin.symlink_to(self.home)
        self.cli('install',False)
        self.assertFalse(self.skill.exists())
