"""Offline regression checks. No access to hardware, trained weights, or the active job."""
import contextlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import common
import control

class Gates(unittest.TestCase):
    def setUp(self):
        self.stack=contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        replacements=dict(ROOT=self.root,JOBS=self.root/'jobs',CURRENT=self.root/'current',
                          TICKET=self.root/'ticket',STOP_MARK=self.root/'stop')
        self.stack.enter_context(patch.multiple(control,**replacements))
        self.stack.enter_context(patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(self.root)}))
        self.stack.enter_context(patch.object(control,'tmux_active',return_value=False))
        self.stack.enter_context(patch.object(control,'verify',return_value=31))
        self.stack.enter_context(patch.object(control,'source_check',return_value={'frames':2}))
        self.node=self.stack.enter_context(patch.object(control.subprocess,'Popen',side_effect=AssertionError('device/process launch')))
    def test_busy(self):
        with patch.object(control,'busy',return_value=True),self.assertRaises(ValueError):
            control.check('A_red','dry')
    def test_no_confirmation(self):
        t=control.check('A_red','dry')
        with self.assertRaises(ValueError): control.start('A_red','dry',t['token'],False)
    def test_mode_change(self):
        t=control.check('A_red','dry')
        with self.assertRaises(ValueError): control.start('A_red','live',t['token'],True)
    def test_case_change(self):
        t=control.check('A_red','dry')
        with self.assertRaises(ValueError): control.start('B_red','dry',t['token'],True)
    def test_expiry(self):
        t=control.check('A_red','dry')
        row=control.loadfile(control.TICKET);row['expires']=time.monotonic()-1;control.save(control.TICKET,row)
        with self.assertRaises(ValueError): control.start('A_red','dry',t['token'],True)
    def test_stop_before_start(self):
        t=control.check('A_red','dry')
        control.stop()
        with self.assertRaises(ValueError): control.start('A_red','dry',t['token'],True)
    def test_unverified_live(self):
        with self.assertRaisesRegex(ValueError,'저장 영상'): control.check('B_blue','live')
    def test_external_live_lock(self):
        with control.operating_lock(),self.assertRaises(ValueError): control.check('C_red','dry')
    def test_bad_sha(self):
        with patch.object(common,'model',return_value=self.root):
            (self.root/'model.safetensors').write_bytes(b'test only')
            with self.assertRaisesRegex(ValueError,'SHA'): common.verify('B_blue')
    def test_missing_camera(self):
        data=self.root/'event.json'
        data.write_text(json.dumps({'frames':[{'images':{}},{'images':{}}]}))
        with patch.object(control,'SOURCE',data),self.assertRaises(ValueError):
            self.original_source()
    original_source=staticmethod(control.source_check)

if __name__=='__main__': unittest.main(verbosity=2)
