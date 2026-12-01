"""Use stdin as the preexisting consumer, or emit an instrumented response on the named streams."""
import json
import sys

if len(sys.argv) == 1:
    assert json.load(sys.stdin) == {"value": 17}
else:
    stream = {"stdout": sys.stdout, "stderr": sys.stderr}[sys.argv[1]]
    print("diagnostic", file=stream)
    print(json.dumps({"value": 17}))
