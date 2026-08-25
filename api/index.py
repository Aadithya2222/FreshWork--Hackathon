import sys
import os

# Add backend directory to sys.path so modules like database, schemas, agents, tools resolve
current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(os.path.dirname(current_dir), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

os.environ["VERCEL"] = "1"

from main import app
