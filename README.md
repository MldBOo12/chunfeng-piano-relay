# 春风吹 · 十位大师钢琴接力原工程

**第一次做？[打开懒人版，复制这段话给 AI](docs/懒人版.md)**，再附上钢琴谱 PDF 或按页码排好的图片。

这是「春风吹」系列的制作工程，包含实际成片使用的 3D 钢琴舞台配置、合成脚本、头像和人物分层、手部动作、封面模板及时间线配方。Notefall 固定在原工程所用的提交，原制作的键盘和导出改动保存在补丁中。

## 让 Agent 拉下完整仓库

在 WorkBuddy 等可以操作本地目录的 Agent 里打开你存放项目的文件夹，发送下面的任务。确认客户端提示中的工作目录和命令。

```text
把我的原工程完整克隆到当前目录，包括固定版本的 Notefall 子模块：

git clone --recurse-submodules https://github.com/MldBOo12/chunfeng-piano-relay.git

克隆完成后，读取仓库的 README.md、docs/使用教程.md 和 docs/给AI的教程.md。
接下来用 制作/ 里的原流程做视频。我会发 PDF 或乐谱图片，也可以提供 MIDI / MusicXML、曲名、可用的音色库路径，以及需要的封面、背景和字幕。
```

- [原工程使用教程](docs/使用教程.md)
- [可直接复制给 WorkBuddy 的完整任务](docs/给AI的教程.md)

代码按仓库的 MIT 许可发布。Notefall 子模块及相应补丁依上游 PolyForm Shield 1.0.0 条款，见 [许可与署名](NOTEFALL-LICENSE.md)。系列人物与背景随工程提供作示例，保持素材署名。音源、曲谱、歌词和第三方专辑封面由使用者按授权提供。

YDP Grand Piano by Roberto / FreePats，基于 Zenph Studios 为 OLPC 录制的 Yamaha Disklavier Pro 采样，CC BY 3.0。 [YDP Grand Piano](https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html)
