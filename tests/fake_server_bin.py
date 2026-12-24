#!/usr/bin/env python3
"""Stand-in for the llama-server binary: parses --port, serves the fake API."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tests import fake_llama

port = int(sys.argv[sys.argv.index("--port") + 1])
print("fake llama-server starting", flush=True)
time.sleep(0.6)  # simulate model loading
fake_llama.start(port)
print("server is listening", flush=True)
while True:
    time.sleep(1)
