import subprocess
import sys
from importlib.metadata import version


if __name__ == "__main__":
    uv_version = subprocess.check_output(["uv", "--version"], text=True).split()[1]
    print(f"nxt-python-version: {version('nxt-python')}")
    print(f"uv-version: {uv_version}")
    print(f"python-version: {sys.version.split()[0]}")
