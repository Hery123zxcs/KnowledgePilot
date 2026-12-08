import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import evaluate

class EvaluationLifecycle(unittest.TestCase):
    def test_atomic_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'results.json'
            evaluate.atomic_json(p,[{'id':1}])
            self.assertEqual(json.loads(p.read_text()),[{'id':1}])
            self.assertFalse(p.with_suffix('.json.tmp').exists())

    def test_original_failure_survives_cleanup_failure(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d); (base/'dataset.json').write_text('[]')
            worker=base/'worker'; worker.mkdir()
            (worker/'rows.json').write_text('[{"id":1}]')
            with patch.object(evaluate,'BASE',base),patch('sys.argv',['evaluate.py']),patch.object(evaluate.tempfile,'mkdtemp',return_value=str(worker)),patch.object(evaluate.subprocess,'run') as run,patch.object(evaluate,'cleanup',side_effect=PermissionError('mock locked')),patch('sys.stderr'):
                run.return_value.returncode=7
                with self.assertRaisesRegex(RuntimeError,'退出码7'): evaluate.main()
            self.assertEqual(json.loads((base/'evaluation_results.json').read_text()),[{'id':1}])

    def test_user_database_not_cleanup_target(self):
        with self.assertRaises(ValueError): evaluate.cleanup(evaluate.BASE/'data')

if __name__=='__main__': unittest.main()
