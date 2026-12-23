"""Runs every test file, three at a time, each in a python of its own: what `make test` does. Ends with 1 if one failed.
`python3 -B -m unittest discover -s Tests` runs the same tests one after the other."""
import concurrent.futures
import os
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
# These take longest, so they begin first.
FIRST = ["test_publish_goes_on.py", "test_publish_stops.py", "test_publish_waits.py", "test_build.py", "test_pack_content.py"]


def run(name):
    done = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", name[:-len(".py")]], cwd=TESTS, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, done.returncode, done.stdout.decode("utf-8", "replace")


def main():
    names = [name for name in sorted(os.listdir(TESTS)) if name.startswith("test_") and name.endswith(".py")]
    names.sort(key=lambda name: FIRST.index(name) if name in FIRST else len(FIRST))
    failed = []
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for name, code, said in pool.map(run, names):
            # A test file that ran no test at all has not passed.
            count = next((line for line in said.splitlines() if line.startswith("Ran ")), "ran nothing")
            if code or count == "ran nothing" or count.startswith("Ran 0 "):
                failed.append(name)
                print(said)
            print("%s %s: %s, %s" % ("✗" if name in failed else "✓", name, count, said.strip().splitlines()[-1]), flush=True)
            for reason in sorted({line.split("... skipped ")[1] for line in said.splitlines() if "... skipped " in line}):
                print("  skipped: " + reason, flush=True)
    print("✗ failed: " + ", ".join(failed) if failed else "✓ every test passed or was skipped with its reason")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
