"""Create a reproducible, fictional Git repository; never overwrite a target."""
from pathlib import Path
import shutil
import subprocess
import sys

source=Path(__file__).resolve().parents[1]/'examples'/'demo_repo'
target=Path(sys.argv[1] if len(sys.argv)>1 else '.demo-repo').resolve()
if target.exists():
    raise SystemExit(f'Refusing to overwrite existing {target}')
shutil.copytree(source,target)
def git(*args):
    subprocess.run(['git','-C',str(target),*args],check=True,stdout=subprocess.DEVNULL)
git('init','-b','main')
git('config','user.name','RepoSentinel Demo')
git('config','user.email','demo@example.invalid')
git('add','.')
git('commit','-m','Initial fictional shop')
with (target/'shop'/'auth.py').open('a') as f:
    f.write('\n# Demo revision: auth policy documented.\n')
git('add','shop/auth.py')
git('commit','-m','Document authentication policy')
with (target/'shop'/'routes.py').open('a') as f:
    f.write('\n# Demo revision: route documented.\n')
git('add','shop/routes.py')
git('commit','-m','Document user route')
print(target)
