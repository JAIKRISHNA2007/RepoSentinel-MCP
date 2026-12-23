import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from reposentinel.analyzer import Repository, AuditError

ROOT=Path(__file__).resolve().parents[1]

class AnalyzerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'fixture'
        subprocess.run(['python',str(ROOT/'scripts/make_demo.py'),str(cls.root)],check=True,capture_output=True)
        cls.repo=Repository(cls.root)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_inventory(self): self.assertEqual(self.repo.summary()['python_files'],8)
    def test_test_file_count(self): self.assertEqual(self.repo.summary()['test_files'],2)
    def test_inventory_limit(self): self.assertTrue(self.repo.summary(1)['paths_truncated'])
    def test_import_edges(self): self.assertEqual(self.repo.dependencies()['internal_edges'],5)
    def test_relative_import(self): self.assertIn({'importer':'shop/users.py','dependency':'shop/auth.py','line':1,'import':'shop.auth.verify_user'},self.repo.dependencies()['evidence'])
    def test_absolute_import(self): self.assertTrue(any(x['importer']=='tests/test_auth.py' for x in self.repo.dependencies()['evidence']))
    def test_complexity(self): self.assertEqual(self.repo.issues()['rule_counts']['COMPLEX_FUNCTION'],1)
    def test_mutable_default(self): self.assertEqual(self.repo.issues()['rule_counts']['MUTABLE_DEFAULT'],1)
    def test_issue_limit(self): self.assertTrue(self.repo.issues(1)['truncated'])
    def test_direct_impact(self): self.assertEqual(self.repo.impact('shop/auth.py')['direct_dependents'],2)
    def test_transitive_impact(self): self.assertEqual(self.repo.impact('shop/auth.py')['potential_dependents'],4)
    def test_depth(self): self.assertEqual(self.repo.impact('shop/auth.py',1)['potential_dependents'],2)
    def test_dependency_chain(self): self.assertEqual(self.repo.impact('shop/auth.py')['affected'][-1]['dependency_chain'],['tests/test_routes.py','shop/routes.py','shop/users.py','shop/auth.py'])
    def test_relevant_tests(self): self.assertEqual(self.repo.impact('shop/auth.py')['suggested_tests'],['tests/test_auth.py','tests/test_routes.py'])
    def test_unknown_path(self):
        with self.assertRaises(AuditError): self.repo.impact('missing.py')
    def test_escape(self):
        with self.assertRaises(AuditError): self.repo.impact('../private.py')
    def test_absolute_path(self):
        with self.assertRaises(AuditError): self.repo.impact('/etc/private.py')
    def test_windows_path_escape(self):
        with self.assertRaises(AuditError): self.repo.impact('C:\\private.py')
    def test_bad_limit(self):
        with self.assertRaises(AuditError): self.repo.summary(0)
    def test_bad_depth(self):
        with self.assertRaises(AuditError): self.repo.impact('shop/auth.py',21)
    def test_history(self): self.assertEqual(self.repo.history()['commits_examined'],3)
    def test_hotspots(self): self.assertEqual(self.repo.history()['hotspots'][0],{'file':'shop/auth.py','commits_touched':2})
    def test_history_limit(self): self.assertEqual(self.repo.history(1)['commits_examined'],1)
    def test_test_gaps(self): self.assertEqual(self.repo.test_gaps()['potential_gaps'],['shop/inventory.py','shop/payments.py','shop/users.py'])
    def test_static_mapping(self): self.assertEqual(self.repo.test_gaps()['mapped_modules'],2)
    def test_report(self): self.assertEqual(self.repo.report()['quality']['total_findings'],2)
    def test_no_code_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'evil.py').write_text("raise RuntimeError('executed')\n")
            self.assertEqual(Repository(p).summary()['python_files'],1)
    def test_syntax_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'broken.py').write_text('def ???\n')
            self.assertEqual(Repository(p).issues()['findings'][0]['rule'],'PARSE_ERROR')
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'link.py').symlink_to(self.root/'shop/auth.py')
            self.assertEqual(Repository(p).summary()['python_files'],0)
    def test_no_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn('unavailable',Repository(tmp).report()['history'])
    def test_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'a.py').write_text('import b\n'); (p/'b.py').write_text('import a\n')
            self.assertEqual(Repository(p).impact('a.py')['potential_dependents'],1)
    def test_manifest_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'requirements.txt').write_text('requests>=2\nprivate @ https://user:secret@example.com/pkg\nhttps://secret@example.com\n')
            value=Repository(p).dependencies()['declared_dependencies']
            self.assertEqual(value,['private','requests'])
    def test_src_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'src/pkg').mkdir(parents=True); (p/'src/pkg/a.py').write_text('from . import b\n'); (p/'src/pkg/b.py').write_text('x=1\n')
            self.assertEqual(Repository(p).dependencies()['internal_edges'],1)
