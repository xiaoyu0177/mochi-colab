---
name: mochi-colab
description: 用户要接入 Google Colab、验证 T4 或借云端 GPU 跑短时 Python 任务时使用。支持检查安装和授权、验证 CUDA 实算、下载成果和核对资源释放。
---

# 麻薯的云端算力

独立按需使用。不要接入自由活动、日记、定时唤醒或常驻服务。所有相对路径都以本技能目录为起点。不要读取其他技能的状态。

## 初次安装

1. 阅读本目录的 README 和脚本，独立保存到 Muse 的自定义技能目录。已有同名技能时先检查版本，别覆盖其他内容。
2. 运行 `python3 -B -m unittest discover -s tests -v`。按安装请求运行 `python3 -B scripts/colab_check.py network` 和 `python3 -B scripts/setup_colab.py install`。网络受限时报告失败的主机和步骤，不绕过网络限制。
3. 用 `python3 -B scripts/setup_colab.py check` 复查。在宿主里确认能搜索到并手动调用 mochi-colab。只有宿主能确认技能识别。首次安装到此为止，不登录、不申请机器。
4. 需要 Google 授权时让用户在可直接操作的私密终端运行 `"$HOME/.local/share/mochi-colab/0.8.1/venv/bin/colab" sessions`。不要通过聊天、截图、剪贴板工具、脚本参数或日志收取密码、授权码、令牌或会话文件。无法提供私密输入时停在这里。
5. 用户完成授权后再运行 `python3 -B scripts/colab_check.py verify`。若授权或余额无法核对，只说明卡在哪一步。不要代为购买、升级、换号或开启计费。

## 借用算力

- 只处理用户明确指定的任务。说明要发送的脚本、输入和可能的额度消耗。仅在对应范围已经获准时开始。用户只接受完全免费且无法确保时，停在 verify。
- 验证 T4 需用户同意本次可能消耗计算单元。运行 `python3 -B scripts/colab_check.py probe --allow-compute` 一次。成功时报告返回的真实设备、运算结果和会话回查状态。失败不自动换卡，不反复申请。
- 其他任务用 `C="$HOME/.local/share/mochi-colab/0.8.1/venv/bin/colab"`，通过 `"$C" skill` 和 `"$C" help 子命令` 查看随版本提供的用法。先检查脚本、数据大小、依赖和网络访问。只传本次获准的最少文件。不要传聊天记录、私有配置、浏览器数据或整个工作目录。不要默认挂载 Drive。
- 只要标准输出时优先 `run`，不用 `--keep`。要保留文件时按 README 的命名会话流程执行。下载后核对文件可读性、尺寸或摘要。失败也要收尾。只停止本次创建的会话，再查 sessions。中断时先核对残留，不碰别人的任务。

## 反馈

分开报告已核实的安装、技能识别、授权、真实 GPU 运算和释放状态。没跑过的标为未验证。只给用户需要的结果和经过脱敏的故障说明。不要把演示、模拟结果或安装成功记成真实的 GPU 经历。
