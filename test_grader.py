import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import reproduce
from rebuild_report import rebuild
import archive_rehearsal as archive
import evaluation_acquisition as gate

class GraderChecks(unittest.TestCase):
    def test_fresh_delta_not_frozen_pass(self):
        old={'score':'1.2','Best':'60/40'}
        new={'score':'1.200001','Best':'EW'}
        self.assertFalse(reproduce.compare(new,old,False).iloc[:,4].any())
        with self.assertRaises(ValueError):
            reproduce.compare(new,old,True)
        with self.assertRaises(ValueError):
            reproduce.compare({},old,False)

    def test_frozen_inputs_required(self):
        with tempfile.TemporaryDirectory() as td, patch.object(reproduce,'run') as launch:
            with self.assertRaises(FileNotFoundError):
                reproduce.frozen(Path(td),Path(td),json.loads((reproduce.ROOT/'training_reference.json').read_bytes()))
            launch.assert_not_called()

    def test_render_no_scoring_and_reject_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            slot=root/'synthetic'
            raw=gate.approval_bytes(exit_cost_legs=1)
            pin=gate.sha256(raw)
            gate.attempt(slot,raw,pin,gate.synthetic_provider,archive_only=True)
            report=archive.score_archive(slot,pin,gate.sha256((slot/'outcome.json').read_bytes()))
            digest=gate.sha256((report/'manifest.json').read_bytes())
            with patch('evaluation_runner.evaluate',side_effect=AssertionError('rescore')), patch('socket.socket.connect',side_effect=AssertionError('network')):
                dest=rebuild(report,digest,root/'regenerated')
                self.assertEqual(len(list(dest.glob('*.csv'))),6)
                for key in ('F07','F08','F09'):
                    self.assertEqual((dest/(key+'.png')).read_bytes(),(report/(key+'.png')).read_bytes())
                with self.assertRaises(ValueError):
                    rebuild(report,'0'*64,root/'invalid')
                file=report/'result-wealth.csv'
                file.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    rebuild(report,digest,root/'invalid')
                file.unlink()
                with self.assertRaises(ValueError):
                    rebuild(report,digest,root/'invalid')
                self.assertFalse((root/'invalid').exists())

