# ship-and-watch (Working Prototype)

What to click on when you open the demo:
-> Deploy Good Release — Watch preflight checks pass, the app deploys itself, smoke tests succeed, and metrics are updated.
-> Deploy Bad Config — Watch a preflight check catch an insecure password before anything is deployed, stopping the pipeline early.
-> Deploy Bad Code — Watch the app deploy, fail its smoke tests, and automatically roll back to the last known-good version while an alert fires.

The demo runs in a safe simulation mode — no real cloud cluster is touched.

What Problem Does It Solve?
Every software release asks five simple questions:
-> Is the environment ready? (Is the database working? Are all settings correct? Is there enough disk space? Are other connected services online?)
-> Did the update install properly?
-> Does the app actually work? (Quick automated tests)
-> What if it's broken? (Automatically switch back to yesterday's working version)
-> Is it healthy now? (Watch for crashes, slowness, and errors, and alert the team)

Most teams do this with fragile scripts and guesswork. Ship & Watch puts the entire process into one simple settings file.

How It Works:
-> Pre-flight Check — Before releasing, it checks the database, settings, disk space, and connected services. If anything is wrong, the release stops immediately.
-> Build & Deploy — Packages the app into a container (Docker) and installs it automatically through a Jenkins pipeline.
-> Smoke Tests — Runs quick automated tests against the live app. If the tests fail, it automatically rolls back to the last known-good version.
-> Watch & Alert — Prometheus and Grafana continuously track uptime, speed, error rates, and deployment history. If something breaks, alerts fire.

How to Run It Locally:
1. Run the live demo web interface:

bash:
pip install -r requirements.txt
python demo/app.py

-> Then open http://localhost:5000 and click through the release scenarios.

2. Check readiness from the command line:

bash
python preflight/check_runner.py --config config/shipwatch.yaml

-> It prints a simple PASS/FAIL list.

3. Deploy and test (with automatic rollback):

bash
bash deploy/deploy.sh v1.0.0

-> If tests pass, it records v1.0.0 as safe. If tests fail, it restores the previous working version automatically.

4. Watch the app:
Open the Grafana dashboard to see uptime, speed, error rates, and deployment history.
