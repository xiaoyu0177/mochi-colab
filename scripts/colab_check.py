#!/usr/bin/env python3
"""Check Colab connectivity. Only 'probe --allow-compute' may request a VM."""
import argparse
import hashlib
from http.client import HTTPException
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid

from setup_colab import CLI, check

PROBE = Path(__file__).with_name("gpu_probe.py")
DIGEST = "074e3a13bb34f5898fe68d24c8020b9eee2e84e2f8e08c28d8ac3cf1ac21e271"
HOSTS = ("pypi.org", "files.pythonhosted.org", "accounts.google.com",
         "oauth2.googleapis.com", "colab.research.google.com",
         "colaboratory.googleapis.com")


def network():
    """Probe HTTPS without following redirects, sending cookies or signing in."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    failed = False
    for host in HOSTS:
        req = urllib.request.Request("https://" + host + "/", method="HEAD")
        try:
            with opener.open(req, timeout=8) as response:
                code = response.status
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
        except (OSError, HTTPException) as error:
            print(host, type(error).__name__)
            failed = True
            continue
        print(host, "HTTP", code)
        failed |= code in (403, 407, 429, 451) or code >= 500
    print("仅检查站点响应。收到 HTTP 响应也无法证明登录和分配资源可用。")
    return int(failed)


def call(*args, timeout=60):
    return subprocess.run([CLI, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout,
                          stdin=subprocess.DEVNULL)


def sessions():
    response = call("sessions")
    if response.returncode:
        raise RuntimeError("会话查询失败。请检查网络和系统密钥环，由本人在私密终端完成授权。")
    if response.stdout.strip() == "[colab] No active sessions found on server.":
        return set()
    endpoints = set(re.findall(r"^\[[^\]]+\] (\S+) \| Hardware:", response.stdout, re.M))
    if not endpoints:
        raise RuntimeError("无法识别会话列表，请在私密终端核对。")
    return endpoints


def verify():
    check()
    current = sessions()
    print("已通过 Google 会话查询。")
    usage = call("usage")
    balance = re.search(r"^Current balance: (-?\d+\.\d+) compute units$", usage.stdout, re.M)
    if usage.returncode or not balance:
        raise RuntimeError("无法核对计算额度，不申请资源。")
    if float(balance[1]) > 0:
        print("账号有付费计算单元，运行任务可能扣除余额。")
    else:
        print("未查到正余额，可用免费资源以 Google 实际分配为准。")
    return current


def probe():
    data = PROBE.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise RuntimeError("测试脚本发生变化，已停止。")
    before = verify()
    name = "mochi-" + uuid.uuid4().hex[:12]
    print(f"准备申请一次 T4，测试名为 {name}。", flush=True)
    with tempfile.TemporaryDirectory(prefix="mochi-test-") as tmp:
        script = Path(tmp) / "gpu_probe.py"
        script.write_bytes(data)
        released = False
        try:
            result = call("run", "-s", name, "--gpu", "T4", "--timeout", "90",
                          script, timeout=300)
            gpu = re.search(r"^MOCHI_CUDA_OK ([A-Za-z0-9 ._()+-]{1,80}) 29\s*$",
                            result.stdout, re.M)
            if result.returncode or not gpu:
                raise RuntimeError("未证实 GPU 运算成功。可能是配额、网络、运行环境或授权问题。")
            print("CUDA 实算通过，设备为", gpu[1])
        finally:
            try:
                after = sessions()
                released = not (after - before)
            except (RuntimeError, OSError, subprocess.TimeoutExpired):
                pass
            if not released:
                print(f"释放未确认。请在 Colab 核对本次 {name}，不要停止其他任务。", file=sys.stderr)
        if not released:
            return 2
        print("已回查，服务端没有新增的活动会话。")
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("network")
    actions.add_parser("verify")
    test = actions.add_parser("probe", allow_abbrev=False)
    test.add_argument("--allow-compute", action="store_true", required=True,
                      help="同意申请一次 T4，可能消耗计算单元")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == "network":
            return network()
        if args.action == "verify":
            verify()
            return 0
        return probe()
    except RuntimeError as error:
        print(error, file=sys.stderr)
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        print(type(error).__name__, "检查中断，请核对本次进度。", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
