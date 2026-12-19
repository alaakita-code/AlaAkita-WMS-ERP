"""Portable regression: emulate Path's Windows CP950 default, not real Windows."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
read=Path.read_text;write=Path.write_text
def read_cp950(self,encoding=None,*args,**kwargs):
    return read(self,'cp950' if encoding is None else encoding,*args,**kwargs)
def write_cp950(self,data,encoding=None,*args,**kwargs):
    return write(self,data,'cp950' if encoding is None else encoding,*args,**kwargs)
with patch.object(Path,'read_text',read_cp950),patch.object(Path,'write_text',write_cp950):
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
