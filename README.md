# 🍡 Mochi Colab · 麻薯的云端算力

让 Muse 在需要时借用 Google Colab 运行短时 Python 任务。这个独立技能不依赖 mochi-life，不修改它的状态、日记或唤醒时间。安装只在本机准备命令行工具。Google 分配的 GPU 位于远端，任务结束后应释放。

## 发给麻薯

> 麻薯，请检查 https://github.com/xiaoyu0177/mochi-colab ，把 mochi-colab 单独装进你的自定义技能目录，保留 SKILL.md、skill.yaml、scripts 和 tests。按 README 完成离线测试、网络检查、安装和技能识别。保留其他技能和定时任务。先别登录 Google、申请机器或花额度。告诉我你实际验证到了哪一步，需要我亲自授权时停下来。

也可以[下载源码包](https://github.com/xiaoyu0177/mochi-colab/archive/refs/heads/main.zip)。解压后将最外层目录命名为 `mochi-colab`。如果 Muse 不支持自动发现，请从该目录手动调用。官方 CLI 的 `colab-operator` 指南随工具提供，无须另外安装第二个技能。

## 1 · 安装和本机检查

面向 Linux。脚本需要 Python 3.9 以上。官方 CLI 需要 Python 3.12 以上，推荐使用已安装的 uv，也支持带 venv 和 pip 的 Python 3.12。请在技能根目录运行。

```sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/colab_check.py network
python3 -B scripts/setup_colab.py install
python3 -B scripts/setup_colab.py check
```

- 离线测试用模拟数据，不联网。网络检查单独发送 HTTPS 请求，不登录。站点根路径返回 404 或 405 仍可能正常，403、超时等需要结合实际报错判断。
- 安装器从 PyPI 获取固定版本 0.8.1，核对主安装包的 SHA-256，再在 `~/.local/share/mochi-colab/0.8.1/venv` 安装依赖。依赖由包管理器解析。uv 在必要时可能下载 Python 3.12。安装不需要 sudo，不修改系统 Python 或 shell 启动文件。
- 重复安装只检查已有目录。若目录损坏，先将对应版本目录移到备份位置，再重试。不要把凭据放在仓库里。
- 本机检查核对 CLI 版本和随附操作指南。还需要在 Muse 里单独搜索并试着调用技能。

## 2 · 由本人授权

只有你能直接操作这台机器的私密终端时才继续。在该终端运行下面两行。每次新开终端都要重新设置变量 C。

```sh
C="$HOME/.local/share/mochi-colab/0.8.1/venv/bin/colab"
"$C" sessions
```

首次登录按官方 CLI 的提示打开 Google 授权页。查看账号和申请的权限，确认接受后再继续。如果出现授权码，只在原来的私密终端输入。不要发给聊天机器人。没有安全输入方式时先停在安装阶段。Linux 系统密钥环不可用时可能无法保存授权，请检查密钥环，不把令牌写入源码或聊天记录。

```sh
python3 -B scripts/colab_check.py verify
```

这一步查询会话和计算单元，不创建机器。余额为零也无法保证一定分到 T4。有付费余额时运行任务可能扣减计算单元。只接受免费且无法确认的情况下，到这里即可。

## 3 · 可选的 T4 实测

仅在明确接受本次可能消耗额度后执行一次。只上传仓库内经过摘要核对的短脚本，不读取个人素材。它用 PyTorch 在 CUDA 上计算 2² + 3² + 4²，预期为 29。

```sh
python3 -B scripts/colab_check.py probe --allow-compute
```

程序用独立的随机会话名执行 `colab run`。官方 CLI 会尝试释放机器，随后脚本再对比服务端会话清单。若实算成功但无法确认释放，退出码为 2。若出现中断、资源不足或释放未确认，先运行 `"$C" sessions`，只对核实属于本次的会话执行 `"$C" stop -s 会话名`。若本机已丢失会话记录，到 Colab 网页管理运行时。不要直接重跑或停止全部会话。

## 4 · 运行自己的任务

运行前核对脚本、数据和额度。CLI 会把指定脚本传到远端，不会自动复制同级依赖或数据。脚本和输出可能保存在本地 CLI 历史中，请勿包含密钥。仅需终端结果时用 `"$C" run --gpu T4 脚本路径`。需要取回文件时，按以下顺序在同一终端操作。

| 阶段 | 做法 |
| --- | --- |
| 准备 | 设置 C，选择唯一的会话名，例如 `S="mochi-$(python3 -c 'import uuid; print(uuid.uuid4().hex[:12])')"`，记录名字 |
| 申请 | `"$C" new -s "$S" --gpu T4`，申请失败时停止后续操作 |
| 输入 | 按需用 `"$C" upload -s "$S" input.wav /content/input.wav` 传入已获准的文件 |
| 执行 | `"$C" exec -s "$S" -f task.py`，让自己的脚本把结果写到约定路径 |
| 取回 | 用 `"$C" download -s "$S" /content/result.wav result.wav` 下载到私有工作目录，检查结果可读且内容完整 |
| 收尾 | 只要创建成功，即使执行失败也要运行 `"$C" stop -s "$S"`，再用 `"$C" sessions` 回查 |

表中的音频文件和 `task.py` 是路径示例，需要自行提供。分配到的硬件、连续运行时间和可用额度由 Google 决定。不要用 Colab 托管常驻服务或规避平台限制。

## 停用

先确认本次会话已经释放。如需退出登录，在私密终端运行 `"$C" logout`，并按需在 Google 账号中撤销授权。若该账号也用于其他 Colab CLI 工作，先确认退出登录的影响。移除本技能目录和本技能专用的版本目录即可，不要删除其他应用共用的配置。

[Google Colab CLI](https://github.com/googlecolab/google-colab-cli) · [PyPI 0.8.1 发布记录](https://pypi.org/project/google-colab-cli/0.8.1/) · [Google 资源限制与使用说明](https://research.google.com/colaboratory/faq.html)

这是为 Muse 编写的独立适配项目，与 Google 和 Muse 官方没有从属关系。
