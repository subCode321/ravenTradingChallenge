import subprocess
import sys
import time


def test_second_copy_with_same_config_refuses_to_start(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text(
        f'data_dir = "{(tmp_path / "data").as_posix()}"\n'
        f'log_dir = "{(tmp_path / "logs").as_posix()}"\n'
        "keep_awake = false\n"
        "[[connections]]\n"
        'name = "x"\nvenue = "binance_spot"\n'
        'url = "ws://127.0.0.1:9/stream"\n'          # nothing listens: it just keeps retrying
        'streams = ["btcusdt@bookTicker"]\n'
    )
    first = subprocess.Popen([sys.executable, "-m", "collector", "--config", str(cfg)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2)
        assert first.poll() is None, "first copy should still be running"
        second = subprocess.run([sys.executable, "-m", "collector", "--config", str(cfg)],
                                capture_output=True, text=True, timeout=30)
        assert second.returncode == 3
        assert "already running" in second.stderr
    finally:
        first.terminate()
        first.wait(10)
