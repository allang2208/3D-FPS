"""Reconstruct a single scoped edit offline without touching an existing file."""
from pathlib import Path
import hashlib, json, argparse

def checksum(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def replay(edit, text):
    text=text.replace('\r\n','\n')
    if checksum(text)!=edit['base_sha256']:
        raise ValueError('Base revision differs. Merge by context, do not overwrite.')
    lines=text.splitlines(True)
    for pos,before,after in reversed(edit['hunks']):
        end=pos+len(before.splitlines())
        if ''.join(lines[pos:end])!=before:raise ValueError('Hunk context error')
        lines[pos:end]=[after]
    result=''.join(lines)
    if checksum(result)!=edit['result_sha256']:raise ValueError('Reconstruction error')
    return result

if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('batch',help='publication or the local snapshot batch from split-edits.json')
    arg.add_argument('source',help='relative path, including Source/FPSGAME/')
    arg.add_argument('base',type=Path,help='root for the matching base revision')
    arg.add_argument('new_file',type=Path,help='new scratch output file, never the production source')
    args=arg.parse_args()
    folder=Path(__file__).resolve().parent
    entries=(json.loads((folder/'consumer-edits.json').read_bytes()) if args.batch=='publication'
             else json.loads((folder/'split-edits.json').read_bytes())[args.batch])
    entry=next(r for r in entries if r['path']==args.source)
    file=(args.base/args.source).resolve()
    if not file.is_relative_to(args.base.resolve()):raise ValueError(args.source)
    result=replay(entry,file.read_bytes().decode('utf-8') if file.exists() else '')
    with args.new_file.open('xb') as out:out.write(result.encode('utf-8'))
