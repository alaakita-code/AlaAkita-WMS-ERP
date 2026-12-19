"""Parse the explicit child-run receipt on POSIX and Windows."""
import re
from pathlib import Path

def report_path(root,output,stage):
    if stage not in ('v2','v3'):raise ValueError('unsupported child stage')
    normalized=output.replace('\\','/').replace('\r\n','\n')
    pattern=rf'\| (reports/verify-{stage}-\d{{8}}-\d{{6}}-\d{{6}}/verification\.json)[ \t]*$'
    matches=re.findall(pattern,normalized,re.MULTILINE)
    if len(matches)!=1:raise ValueError('missing or ambiguous '+stage+' report receipt')
    reports=(Path(root)/'reports').resolve()
    path=(Path(root)/matches[0]).resolve()
    if path.parent.parent!=reports or not path.is_file():raise ValueError('invalid or missing child report')
    return path
