"""Report locally available qualification tools; never promotes formal status automatically."""
import importlib.util,shutil,json,platform
from pathlib import Path
from hashlib import sha256

def inventory():
    return {'python':platform.python_version(),'lean_path':shutil.which('lean'),'lake_path':shutil.which('lake'),'flint_available':importlib.util.find_spec('flint') is not None,'lean_source_sha256':sha256((Path(__file__).resolve().parent/'formal/Cleangine.lean').read_bytes()).hexdigest(),'formal':'NOT_RUN','flint':'NOT_RUN','release':'HOLD'}
if __name__=='__main__':print(json.dumps(inventory(),indent=2))
