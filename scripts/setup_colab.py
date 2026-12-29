#!/usr/bin/env python3
"""Prepare an isolated Colab CLI. Never sign in or allocate a runtime here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

VERSION = "0.8.1"
WHEEL = f"google_colab_cli-{VERSION}-py3-none-any.whl"
# PyPI's Google Cloud publishing attestation for the universal wheel.
SHA256 = "ea7cb8a6a2ec33ac02394dc7be8acd11ca1f31444e1fa529813e8298a1d0b29e"
ROOT = Path.home() / ".local" / "share" / "mochi-colab" / VERSION
CLI = ROOT / "venv" / "bin" / "colab"


def fetch(url):
    with urllib.request.urlopen(url, timeout=25) as response:
        return response.read(2_000_000)


def download(folder):
    meta = json.loads(fetch(f"https://pypi.org/pypi/google-colab-cli/{VERSION}/json"))
    url = next((x["url"] for x in meta["urls"] if x["filename"] == WHEEL), "")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "files.pythonhosted.org":
        raise RuntimeError("未找到 PyPI 官方 wheel。")
    data = fetch(url)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise RuntimeError("安装包摘要与已核对的发布记录不一致，已停止。")
    path = folder / WHEEL
    path.write_bytes(data)
    return path


def local(*args, timeout=45):
    # Never forward package manager logs, environment values or auth links to chat.
    return subprocess.run(args, check=True, timeout=timeout, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def check():
    if not CLI.is_file() or not os.access(CLI, os.X_OK):
        raise RuntimeError("找不到独立版 Colab CLI。请先执行 install。")
    if local(CLI, "version").strip() != f"Version: {VERSION}":
        raise RuntimeError("CLI 版本不匹配，请检查独立环境。")
    if "name: colab-operator" not in local(CLI, "skill").splitlines():
        raise RuntimeError("未能读取随附的 colab-operator 指南。")
    print(f"本机检查通过，Colab CLI {VERSION} 和官方操作指南均可读取。")
    print("本机检查不涉及 Google 授权和 GPU。")


def create_env(wheel):
    env = ROOT / "venv"
    uv = shutil.which("uv")
    options = ["--index-url", "https://pypi.org/simple", "--only-binary", ":all:"]
    if uv:
        local(uv, "venv", "--python", "3.12", env, timeout=240)
        local(uv, "pip", "install", "--python", env / "bin/python",
              *options, wheel, timeout=420)
    else:
        python = shutil.which("python3.12")
        if not python and sys.version_info >= (3, 12):
            python = sys.executable
        if not python:
            raise RuntimeError("需要 uv 或带 venv 的 Python 3.12 及以上版本。")
        local(python, "-m", "venv", env, timeout=120)
        local(env / "bin/python", "-m", "pip", "--isolated", "install",
              *options, wheel, timeout=420)


def install():
    if ROOT.exists() or ROOT.is_symlink():
        check()  # Never replace, update or remove an existing directory.
        return
    with tempfile.TemporaryDirectory(prefix="mochi-colab-") as tmp:
        print("正在从 PyPI 下载并校验官方 CLI。")
        wheel = download(Path(tmp))
        ROOT.mkdir(mode=0o700, parents=True, exist_ok=False)
        try:
            print("正在创建独立环境并安装依赖。")
            create_env(wheel)
            check()
        except BaseException:
            # Only the newly created private version directory belongs to this attempt.
            shutil.rmtree(ROOT, ignore_errors=True)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "check"))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        (install if args.action == "install" else check)()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        tool = Path(error.cmd[0]).name
        print(f"{tool} 执行失败，退出码 {error.returncode}。请检查 Python、venv、依赖源和可用空间。", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(f"{type(error).__name__}。请检查网络、目录权限和 Python 环境。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
