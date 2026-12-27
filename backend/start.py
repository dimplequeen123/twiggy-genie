import os
import subprocess
import sys
import time

port = os.environ["PORT"]

env = os.environ.copy()

env["TWIGGY_API_BASE_URL"] = f"http://127.0.0.1:{port}"

# Initialize Neon database tables before starting services
subprocess.run(
    [sys.executable, "-m", "app.init_db"],
    env=env,
    check=True,
)

processes = [
    subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            port,
        ],
        env=env,
    ),
    subprocess.Popen(
        [
            sys.executable,
            "-m",
            "app.mcp_server",
        ],
        env=env,
    ),
]

try:
    while True:
        for process in processes:
            if process.poll() is not None:
                raise RuntimeError("A service process stopped unexpectedly.")
        time.sleep(2)
except KeyboardInterrupt:
    pass
finally:
    for process in processes:
        process.terminate()