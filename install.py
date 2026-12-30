"""Install only the local plugin and skill; refuse to overwrite any divergence."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
FILES={'plugin':('main.mjs','panel.html','manifest.json','inventory.py'),'skill':('SKILL.md',)}

def identical(path,files):
    return (not path.is_symlink() and path.is_dir()
            and {p.name for p in path.iterdir()}==set(files)
            and all(not (path/n).is_symlink() and (path/n).is_file()
                    and (path/n).read_bytes()==v for n,v in files.items()))

def install(action):
    root=Path.home().resolve()/'.config/alma'
    work=[]
    for name,names in FILES.items():
        folder=root/(name+'s')/'alma-session-hub'
        if folder.resolve()!=folder:
            raise SystemExit('目标目录包含链接，未操作。')
        payload={n:(HERE/name/n).read_bytes() for n in names}
        payload['LICENSE']=(HERE/'LICENSE').read_bytes()
        if folder.exists():
            if not identical(folder,payload):
                raise SystemExit('已有同名目录或文件被改动，未操作。')
            if action=='uninstall':
                work.append((folder,payload))
        elif action=='install':
            work.append((folder,payload))
    if action=='install' and work:
        done=[]
        try:
            for folder,payload in work:
                folder.parent.mkdir(parents=True,exist_ok=True)
                with TemporaryDirectory(dir=folder.parent,prefix='.hub-') as tmp:
                    stage=Path(tmp)/'install'
                    stage.mkdir()
                    for name,data in payload.items():
                        (stage/name).write_bytes(data)
                    if folder.exists() or folder.is_symlink():
                        raise FileExistsError('目标已变化')
                    stage.rename(folder)
                    done.append((folder,payload))
        except Exception:
            for folder,payload in reversed(done):
                if identical(folder,payload):
                    remove(folder,payload)
            raise
    if action=='uninstall':
        for folder,payload in work:
            remove(folder,payload)
    print('已更新目录数',len(work))

def remove(folder,payload):
    if not identical(folder,payload):
        raise SystemExit('文件已更改，停止卸载。')
    for name in payload:
        (folder/name).unlink()
    folder.rmdir()

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','uninstall'])
    install(parser.parse_args().action)
