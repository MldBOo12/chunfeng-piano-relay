# 春风吹 · 十位大师钢琴接力

把一份 MIDI 做成十位作曲家依次接棒的竖屏视频。交棒、手部动画、键盘、字幕和贝多芬的两次重击共用同一条时间线。默认导出 1080×1920、60 fps MP4，同时生成封面和演奏 MIDI。

## 快速开始

在 Debian 或 Ubuntu 上安装 Python 3.10+、FFmpeg（含 libx264）、FluidSynth 和 Noto CJK 字体。下面的示例生成一段原创旋律，再完成渲染与合成。

```bash
sudo apt install python3-venv ffmpeg libfluidsynth3 fonts-noto-cjk
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python relay/prepare.py
./render.sh basic-stage
./render.sh final /path/to/YDP-GrandPiano-20160804.sf2 work/stage.mp4
```

YDP Grand Piano 声音库可从 FreePats 获取。解压后将实际的 `.sf2` 路径传给渲染脚本。示例使用内置 2D 键盘，适合检查流程；要使用制作时的 Notefall 3D 钢琴，请走使用教程中的接入流程。 [FreePats 原声钢琴](https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html)

- `work/final.mp4` 是成片。
- `work/cover.jpg` 是 3:4 发布封面。
- `work/performance.mid` 是实际演奏时间线的 MIDI。
- `work/public/timing.json` 是音符、交棒、重击和踏板的时间线。

## 让 Agent 一键跑

首次准备好依赖与音色库后，把下方命令交给 WorkBuddy 或其他能执行本地命令的 Agent。不给 MIDI 参数时会使用仓库的原创旋律。

```bash
RELAY_SOUNDFONT=/path/to/piano.sf2 ./run.sh song.mid --title '曲名'
```

## 教程

- [使用教程](docs/使用教程.md)涵盖自备 MIDI、原录音片头、字幕、人物素材和 3D 导出。
- [直接交给 AI 的教程](docs/给AI的教程.md)可以整页复制给 Codex 或其他能操作本地文件的助手。

## 许可与素材

本仓库的自编代码与文档采用 [MIT 许可](LICENSE)。Notefall 由 ekkx 开发，依其 [PolyForm Shield 1.0.0 许可](https://polyformproject.org/licenses/shield/1.0.0/) 使用。仓库提供制作接入脚本，Notefall 本体由使用者自行取得。

YDP Grand Piano by Roberto / FreePats 采用 CC BY 3.0，基于 Zenph Studios 为 OLPC 录制的 Yamaha Disklavier Pro 采样。项目示例使用自编旋律和程序生成的图形。往期作品的录音、乐谱、肖像和专辑封面各自适用其来源的权利与许可。 [YDP Grand Piano](https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html)
