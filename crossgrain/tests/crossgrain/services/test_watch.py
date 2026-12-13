import subprocess


def test_watch_reruns_on_source_change(demo):
    import signal, sys, time

    p = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-m",
            "crossgrain",
            "run",
            "app:build",
            "--watch",
            "--interval",
            "0.1",
        ],
        cwd=demo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        deadline = time.monotonic() + 10
        while (
            not (demo / "packages/app/generated/app.txt").exists()
            and time.monotonic() < deadline
        ):
            time.sleep(0.05)
        assert (demo / "packages/app/generated/app.txt").exists()
        # Give the watch loop time to take its baseline snapshot.
        time.sleep(0.4)
        (demo / "packages/core/src.txt").write_text("watch-update\n")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if "watch-update" in (demo / "packages/app/generated/app.txt").read_text():
                break
            time.sleep(0.1)
        assert "watch-update" in (demo / "packages/app/generated/app.txt").read_text()
    finally:
        if sys.platform == "win32":
            p.terminate()
        else:
            p.send_signal(signal.SIGINT)
        output, _ = p.communicate(timeout=5)
    assert "Change detected; rerunning." in output
