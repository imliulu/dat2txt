# dat2txt

把 V2Ray / Xray 的规则库按分类导出成纯文本清单，并通过 GitHub Actions 每天自动更新：

- `geosite.dat` / `dlc.dat`：域名，导出后每行一个域名
- `geoip.dat`：IP，导出后每行一个 CIDR，如 `1.0.1.0/24`

本项目使用 [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat) 发布的 `geosite.dat` 和 `geoip.dat`。这类文件是 Protobuf 二进制格式，不能直接阅读。本项目把它们转换成 TXT 文件，方便在其他工具里使用。

本项目为个人开发自用，所以也仅收纳了自己需要的规则。

### YouTube域名列表
`https://raw.githubusercontent.com/imliulu/dat2txt/main/youtube/youtube.txt`

### 广告域名列表
`https://raw.githubusercontent.com/imliulu/dat2txt/main/advertise/advertise.txt`

### 国外ai域名列表
`https://raw.githubusercontent.com/imliulu/dat2txt/main/ai/ai.txt`


### 准备数据文件

下载 Loyalsoldier 的 `geosite.dat` 和 `geoip.dat`（本项目使用的数据）：

```bash
curl -LO https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geosite.dat
curl -LO https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geoip.dat
```

也可以使用 v2fly 官方的 `dlc.dat`，分类较少，但没有第三方扩充的内容：

```bash
curl -LO https://github.com/v2fly/domain-list-community/releases/latest/download/dlc.dat
```

工具默认读取**当前目录**下的 `geosite.dat`，没有的话再读 `dlc.dat`。使用其他文件（包括 `geoip.dat`）时，可以用 `-d` 指定路径，或者设置环境变量 `DLC_DAT`：

```bash
dat2txt -d /path/to/geosite.dat list
dat2txt /path/to/geosite.dat list      # 同上，文件路径也可以直接写在子命令前面
dat2txt geoip.dat list                 # geoip.dat 用法相同
export DLC_DAT=/path/to/dlc.dat
```

工具会根据文件内容自动判断是 geosite（域名）还是 geoip（IP），下面的子命令两种文件都能用。

### 查看帮助

```bash
dat2txt                 # 不带参数时显示完整帮助和示例
dat2txt export -h       # 查看某个子命令的参数
dat2txt -V              # 查看版本号
```

### 子命令

#### `list`：列出分类（简写 `ls`）

```bash
dat2txt list                     # 列出全部分类和每个分类的规则数
dat2txt list -k google           # 只列出名称包含 google 的分类
dat2txt list --sort count        # 按规则数从多到少排序（另可选 name、file）
```

#### `export`：导出分类（简写 `ex`）

```bash
dat2txt export cn google openai            # 生成 CN.TXT、GOOGLE.TXT、OPENAI.TXT
dat2txt export --all -o out                # 导出全部分类到 out/ 目录
dat2txt export google --attr cn            # 只导出带 @cn 标签的规则
dat2txt export cn --exclude-attr ads       # 排除带 @ads 标签的规则
dat2txt export cn -t domain,full,regexp    # 同时导出正则规则
```

| 参数 | 说明 |
|---|---|
| `分类...` | 一个或多个分类名，不区分大小写 |
| `-a, --all` | 导出全部分类 |
| `-o, --outdir DIR` | 输出目录，默认是当前目录 |
| `-t, --types` | 要导出的规则类型，默认 `domain,full` |
| `--attr ATTR` | 只保留带该标签的规则，可以写多次，需要全部满足 |
| `--exclude-attr ATTR` | 排除带该标签的规则，可以写多次 |
| `-4, --ipv4` / `-6, --ipv6` | 只导出 IPv4 / IPv6，仅对 geoip 文件有效，默认两者都导出 |
| `-q, --quiet` | 不逐个打印导出的文件 |

`-t`、`--attr`、`--exclude-attr` 只对 geosite 文件有效。

导出 geoip：

```bash
dat2txt geoip.dat export cn private        # 生成 CN.TXT、PRIVATE.TXT，每行一个 CIDR
dat2txt geoip.dat export cn -4             # 只导出 IPv4
```

导出结果：每个分类生成一个 `<分类名>.TXT`，每行一个域名或 IP 段，同一文件内已去重，顺序与原文件一致。

分类名写错时，会提示相近的分类名，然后继续导出其余分类：

```
警告: 分类 GOGGLE 不存在，你是不是想找: GOOGLE, KAGGLE, GOOGLEFCM
```

退出码：`0` 表示成功，`1` 表示出错，`2` 表示有部分分类不存在。

#### `search`：查询域名或 IP 属于哪些分类（简写 `s`）

```bash
dat2txt search www.youtube.com
dat2txt search https://claude.ai/new       # 也可以直接粘贴网址
dat2txt geoip.dat search 114.114.114.114   # geoip 文件按 IP 查询，支持 IPv6
```

```
ANTHROPIC                    domain:claude.ai
CATEGORY-AI-!CN              domain:claude.ai
...
```

### 规则类型

每条规则都属于以下四种类型之一：

| 类型 | 含义 | 默认导出 |
|---|---|---|
| `domain` | 匹配该域名及其所有子域名，最常见 | ✅ |
| `full` | 只匹配完全相同的域名 | ✅ |
| `regexp` | 正则表达式，不是具体域名 | ❌ |
| `keyword` | 域名中包含该关键字即匹配 | ❌ |

正则和关键字规则默认不导出，所以导出的条数可能比 `list` 显示的规则数略少。

### 标签

部分规则带有标签，用于进一步筛选，常见的有：

- `@cn`：在中国大陆有服务节点
- `@!cn`：在中国大陆没有服务节点
- `@ads`：广告
- `@telemetry`：数据统计和遥测

## 二、每天自动导出（GitHub Actions）

### 当前导出的清单

在 `lists.conf` 中配置：

| 输出文件 | 来源分类 | 内容 | 条数（约） |
|---|---|---|---|
| `google/google.txt` | `GOOGLE` | Google | 1,000 |
| `twitter/twitter.txt` | `TWITTER` | Twitter / X | 24 |
| `youtube/youtube.txt` | `YOUTUBE` | YouTube | 180 |
| `cn/cn.txt` | `CN` | 中国大陆域名（含 dnsmasq-china-list） | 10.9 万 |
| `cn/china-list.txt` | `CHINA-LIST` | dnsmasq-china-list 原始清单 | 10.8 万 |
| `cn/geolocation-cn.txt` | `GEOLOCATION-CN` | v2fly 维护的中国大陆域名 | 5,600 |
| `cn/cn-all.txt` | `CN` + `CHINA-LIST` + `GEOLOCATION-CN` | 以上三份合并去重 | 11 万 |
| `cn/cn-ip.txt` | geoip `CN` | 中国大陆 IP 段（IPv4 + IPv6） | 5,400 |
| `advertise/advertise.txt` | `CATEGORY-ADS-ALL` | 广告域名（合并多个广告过滤清单） | 21 万 |
| `ai/ai.txt` | `CATEGORY-AI-!CN` | 境外 AI 服务 | 230 |
| `gfw/gfw.txt` | `GFW` | 被墙域名（基于 gfwlist） | 4,500 |
| `proxy/proxy.txt` | `GEOLOCATION-!CN` | 境外域名，与 Loyalsoldier 的 `proxy-list.txt` 一致 | 2.7 万 |

条数是 2026-12-15 的数据，会随上游更新变化。

`cn-all.txt` 中约有 27 个域名来自 `CHINA-LIST`，`CN` 分类特意没有收录它们（多为境外或港澳公司）。这些域名同时出现在 `proxy.txt` 中，用于分流时需要注意。

### 修改要导出的清单

编辑 `lists.conf`，每行的格式是 `<输出名> <分类>`：

```
# 输出到 <输出名>/<输出名>.txt
google      GOOGLE

# 输出名带 / 时当作路径，可以把多个清单放进同一个目录
cn/china-list  CHINA-LIST      # 输出到 cn/china-list.txt

# 多个分类用逗号分隔，会合并去重
ai          CATEGORY-AI-!CN,CATEGORY-AI-CN

# 分类名前加 geoip: 表示从 geoip.dat 导出 IP 段
cn/cn-ip    geoip:CN
lan         geoip:PRIVATE
```

可以先用 `dat2txt list -k 关键字` 查到准确的分类名再填写。改完提交即可，workflow 不需要修改。

### 本地试运行

```bash
bash scripts/export-lists.sh geosite.dat                 # 输出到当前目录
bash scripts/export-lists.sh geosite.dat lists.conf out  # 输出到 out/
bash scripts/export-lists.sh --paths                     # 只列出各清单的输出路径
```

`geoip.dat` 默认从 `geosite.dat` 所在目录读取，也可以用第 4 个参数指定路径。

### 运行流程

workflow 每天北京时间 06:00（UTC 22:00）运行，也可以在 Actions 页面手动触发：

1. 从 Loyalsoldier 发布页下载最新的 `geosite.dat` 和 `geoip.dat`，并用 `.sha256sum` 文件校验
2. 按 `lists.conf` 导出各个清单
3. 有变化时，由 `github-actions[bot]` 提交并推送；没有变化时不会产生提交

某个清单导出失败（比如分类名写错，或导出结果为空）时，其余清单照常更新，但这次运行会标红，日志中会写明是哪个清单出错。

### 启用步骤

1. 把本项目推送到 GitHub 仓库
2. 确认 Actions 有写权限：如果仓库或组织把默认权限设为只读，需要到 **Settings → Actions → General → Workflow permissions** 改成 **Read and write permissions**
3. 在 **Actions** 页面选择 **Update domain lists**，点击 **Run workflow** 手动运行一次，确认各个清单文件已生成

### 注意事项

- 公开仓库如果 60 天没有任何活动，GitHub 会自动停用定时任务，需要到 Actions 页面重新启用。
- `advertise.txt` 约 4.3 MB，`cn/` 下的 `cn.txt`、`china-list.txt`、`cn-all.txt` 每个约 1.3 MB。每天有变化时都会提交新版本，仓库历史会逐渐变大。不需要的清单可以在 `lists.conf` 里删掉。
- `proxy.txt` 默认不包含 `GEOLOCATION-!CN` 中的约 150 条正则规则，原因见上文的“规则类型”。

## 数据来源

域名和 IP 数据来自 [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat)，它基于 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)，并合并了 gfwlist、dnsmasq-china-list 及多个广告过滤清单。版权和许可以各上游项目为准。本项目只负责格式转换，不修改数据内容。
