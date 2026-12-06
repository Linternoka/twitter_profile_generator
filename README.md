# 推特用户画像生成器

本项目是一个本地运行的推文工具箱，支持推文抓取、清洗统计和用户画像生成。

> [!WARNING]
> 仅供学习研究。自动抓取 X（Twitter）可能违反其服务条款，请务必用小号并自行承担风险。

## 功能

- **两种抓取模式**：用户模式归档某账号的全部推文（近期主推文 + 含回复 + 按月补历史）；关键词模式按关键词或标签逐月搜索。
- **多账号与代理**：多cookie多小号，自动轮换缓解单账号限流；配置页行尾加 `|proxy=` 可给账号单独指定出口，没写的账号走全局代理。
- **断点续跑**：数据按月落盘，中断重启后自动跳过已完成部分。
- **清洗统计**：合并去重、日期过滤、文本清洗，输出总量、按年分布、互动、热门标签、高频提及。
- **LLM 画像**：分层采样后分批交给模型提炼，再汇总成画像。拥有五套不同预设（ACG 从业者、通用个人、品牌官方号、内容创作者、专家意见领袖）。

## 安装与运行

```bash
pip install -r requirements.txt
python launcher.py       # 原生窗口（WebView2），默认端口 8001
python app.py            # 或浏览器版：自动打开 http://127.0.0.1:8001
python app.py 8080       # 指定端口
```

`launcher.py` 会打开 WebView2 原生窗口；用 `app.py` 时浏览器打开 <http://127.0.0.1:8001>。

打包版是单文件 exe，双击后以 WebView2 原生窗口运行，不经过浏览器；Windows 10/11 一般自带 WebView2 Runtime，缺失时退回升级提示或浏览器模式。

具体使用方法见 [使用指南](docs/使用指南.md)；完整原理见 [`static/工作原理.md`](static/工作原理.md)。

## 数据位置

程序目录只含代码和只读资源，用户数据含有单独目录（默认 `~/TwitterProfileGenerator/`，可用 `TPG_DATA_DIR` 改）：

```text
~/TwitterProfileGenerator/
├── user_config.json    主配置（凭据掩码回传）
├── configs/            命名配置文件
├── accounts.db         账号库
├── progress.json       任务进度
├── app_settings.json   界面偏好
├── 运行锁.lock         单实例锁
└── output/<模式_目标>/  分片、CSV、画像、简约整理、history 归档
```

输出按目标隔离，同一目标重复运行仍走断点续跑。

## 注意事项

- 国内访问 X 需代理，程序会探测本机 Clash / v2rayN 的端口，也可手动配置。
- 单账号限流约 300 条 / 15 分钟，有条件可利用多账号 + 多 IP提速。
- 想更像浏览器、降低风控时，可装 curl 指纹后端：`pip install "twscrape[curl]"`，再设环境变量 `TWS_HTTP_BACKEND=curl`；不装也能用。
- `search` 抓不到历史回复，近期回复由单独的通道补齐。
- 单实例锁：重复启动会被拒绝；卡死时 `python launcher.py --force` 接管。
- 同一时刻只跑一个抓取进程，避免多个进程抢同一批账号。
- 抓取中断或点停止时，已抓到的推文会存成 `*.partial.csv`，下次运行自动合并续抓。
- 搜过但确实没有数据的月份会留 `.empty` 标记，后续不再重复查；勾「强制重抓最近推文与空月份」可清掉重查。

## 开发

```bash
python tests/test_core.py    # 不联网，验证多预设、ACG 统计、采样等核心逻辑
```

测试会把数据目录临时指到系统临时目录，不会碰 `~/TwitterProfileGenerator/`。CI 在 GitHub Actions 上跑同样的测试（Python 3.10 / 3.12）。

MIT，见 [`LICENSE`](LICENSE)。