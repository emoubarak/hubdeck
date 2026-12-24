import os
import sys
import tempfile

# the tests never read the real instance: an empty one, set before the engine reads its config
os.environ["HUBDECK_HOME"] = tempfile.mkdtemp()
os.environ["HUBDECK_DATA"] = tempfile.mkdtemp()
os.environ.pop("HUBDECK_DEMO", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
