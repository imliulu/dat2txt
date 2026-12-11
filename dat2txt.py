#!/usr/bin/env python3
"""dat2txt - 将 V2Ray/Xray 的 geosite 规则库 (dlc.dat / geosite.dat) 导出为 TXT。"""
import argparse
import difflib
import os
import re
import sys

__version__ = "1.0.0"

TYPE_NAMES = {0: "keyword", 1: "regexp", 2: "domain", 3: "full"}
# 默认数据文件: 环境变量 DLC_DAT > 当前目录的 geosite.dat > dlc.dat
DEFAULT_DAT = os.environ.get("DLC_DAT") or next(
    (f for f in ("geosite.dat", "dlc.dat") if os.path.isfile(f)), "geosite.dat")

EXAMPLES = """\
示例:
  dat2txt list                              列出所有分类及规则数
  dat2txt list -k google                    只列出名称包含 google 的分类
  dat2txt export cn google openai           导出 CN.TXT  GOOGLE.TXT  OPENAI.TXT
  dat2txt export --all -o out               导出全部分类到 out/ 目录
  dat2txt export google --attr cn           只导出带 @cn 标签的规则
  dat2txt export cn --exclude-attr ads      排除带 @ads 标签的规则
  dat2txt export cn --types domain,full,regexp   同时导出正则规则
  dat2txt search www.youtube.com            查询域名命中了哪些分类
  dat2txt -d /path/geosite.dat list         指定其他 dat 文件
  dat2txt /path/geosite.dat list            同上，dat 文件也可以直接写在子命令前面

输出格式: 每个分类一个 <分类名>.TXT，每行一个域名（已去重）。
默认读取当前目录下的 geosite.dat（没有则读 dlc.dat），可用 -d 或环境变量 DLC_DAT 指定。
查看子命令的详细参数: dat2txt <子命令> -h
"""


# ---------------------------------------------------------------- protobuf parsing
def _varint(buf, i):
    result = shift = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        shift += 7
        if b < 0x80:
            return result, i


def _fields(buf):
    """逐个产出 protobuf 消息中的 (字段号, 值)。"""
    i, n = 0, len(buf)
    while i < n:
        key, i = _varint(buf, i)
        field, wire = key >> 3, key & 7
        if wire == 0:
            val, i = _varint(buf, i)
        elif wire == 2:
            size, i = _varint(buf, i)
            val = buf[i:i + size]
            i += size
        elif wire == 1:
            val, i = buf[i:i + 8], i + 8
        elif wire == 5:
            val, i = buf[i:i + 4], i + 4
        else:
            raise ValueError(f"不支持的 wire type {wire}（偏移 {i}）")
        yield field, val


def _parse_domain(buf):
    dtype, value, attrs = 0, "", []
    for f, v in _fields(buf):
        if f == 1:
            dtype = v
        elif f == 2:
            value = bytes(v).decode("utf-8")
        elif f == 3:
            for af, av in _fields(v):
                if af == 1:
                    attrs.append(bytes(av).decode("utf-8").lower())
    return TYPE_NAMES.get(dtype, str(dtype)), value, attrs


def load_geosite(path):
    """返回 {分类名大写: 原始字节}，域名在需要时才解析。"""
    with open(path, "rb") as fh:
        data = memoryview(fh.read())
    cats = {}
    for f, entry in _fields(data):
        if f != 1:
            continue
        for gf, gv in _fields(entry):
            if gf == 1:
                cats[bytes(gv).decode("utf-8").upper()] = entry
                break
    if not cats:
        raise ValueError("文件中没有找到任何分类，可能不是 geosite 格式")
    return cats


def domains_of(entry):
    for f, v in _fields(entry):
        if f == 2:
            yield _parse_domain(v)


# ---------------------------------------------------------------- helpers
def info(msg):
    """统计/提示信息写到 stderr，先刷新 stdout 保证顺序。"""
    sys.stdout.flush()
    print(msg, file=sys.stderr)


def fail(msg, code=1):
    sys.stdout.flush()
    print(f"错误: {msg}", file=sys.stderr)
    sys.exit(code)


def open_dat(path):
    if not os.path.isfile(path):
        fail(f"找不到 dat 文件: {path}\n"
             f"提示: 在 dat 文件所在目录运行，或用 -d 指定路径，例如 dat2txt -d /path/geosite.dat list")
    try:
        return load_geosite(path)
    except (ValueError, IndexError, UnicodeDecodeError) as e:
        fail(f"无法解析 {path}: {e}")


def suggest(name, cats):
    close = difflib.get_close_matches(name, list(cats), n=3, cutoff=0.6)
    sub = [c for c in cats if name in c][:5]
    hints = list(dict.fromkeys(close + sub))[:5]
    return f"，你是不是想找: {', '.join(hints)}" if hints else ""


def parse_types(s):
    types = {t.strip().lower() for t in s.split(",") if t.strip()}
    bad = types - set(TYPE_NAMES.values())
    if bad:
        fail(f"未知的规则类型: {', '.join(sorted(bad))}（可选: domain, full, regexp, keyword）")
    return types


def norm_attrs(items):
    return {a.lower().lstrip("@") for a in items}


# ---------------------------------------------------------------- commands
def cmd_list(args):
    cats = open_dat(args.dat)
    kw = (args.keyword or "").upper()
    rows = [(n, sum(1 for _ in domains_of(e))) for n, e in cats.items() if kw in n]
    if args.sort == "count":
        rows.sort(key=lambda r: -r[1])
    elif args.sort == "name":
        rows.sort()
    if not rows:
        fail(f"没有名称包含 '{args.keyword}' 的分类")
    width = max(len(n) for n, _ in rows)
    for n, c in rows:
        print(f"{n:<{width}}  {c}")
    info(f"\n共 {len(rows)} 个分类")


def cmd_export(args):
    cats = open_dat(args.dat)
    if args.all:
        wanted = list(cats)
    elif args.categories:
        wanted = list(dict.fromkeys(c.upper() for c in args.categories))
    else:
        fail("请指定要导出的分类名，或使用 --all 导出全部\n"
             "提示: 先用 'dat2txt list' 查看有哪些分类")

    missing = [c for c in wanted if c not in cats]
    for c in missing:
        info(f"警告: 分类 {c} 不存在{suggest(c, cats)}")
    wanted = [c for c in wanted if c in cats]
    if not wanted:
        fail("没有可导出的分类")

    types = parse_types(args.types)
    need, drop = norm_attrs(args.attr), norm_attrs(args.exclude_attr)
    os.makedirs(args.outdir, exist_ok=True)
    total = 0
    for name in wanted:
        seen, lines = set(), []
        for dtype, value, attrs in domains_of(cats[name]):
            aset = set(attrs)
            if dtype not in types or not need <= aset or aset & drop:
                continue
            if value not in seen:
                seen.add(value)
                lines.append(value)
        out = os.path.join(args.outdir, name.replace("/", "_").replace("\\", "_") + ".TXT")
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + ("\n" if lines else ""))
        total += len(lines)
        if not args.quiet:
            print(f"{name}: {len(lines)} 个域名 -> {out}")
    info(f"完成: 导出 {len(wanted)} 个分类，共 {total} 个域名")
    if missing:
        sys.exit(2)


def _match(dtype, value, host):
    if dtype == "full":
        return host == value
    if dtype == "domain":
        return host == value or host.endswith("." + value)
    if dtype == "keyword":
        return value in host
    if dtype == "regexp":
        try:
            return re.search(value, host) is not None
        except re.error:
            return False
    return False


def cmd_search(args):
    cats = open_dat(args.dat)
    host = args.domain.strip().lower().rstrip(".")
    host = re.sub(r"^[a-z]+://", "", host).split("/")[0].split(":")[0]
    hits = 0
    for name, entry in cats.items():
        for dtype, value, attrs in domains_of(entry):
            if _match(dtype, value, host):
                tag = " ".join("@" + a for a in attrs)
                print(f"{name:<28} {dtype}:{value} {tag}".rstrip())
                hits += 1
    if not hits:
        info(f"{host} 没有命中任何分类")
        sys.exit(1)
    info(f"\n{host} 共命中 {hits} 条规则")


# ---------------------------------------------------------------- CLI
class _Formatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog):
        super().__init__(prog, max_help_position=32)


def _add_help(sp):
    sp._optionals.title = "选项"
    sp._positionals.title = "参数"
    sp.add_argument("-h", "--help", action="help", help="显示帮助信息并退出")
    return sp


def build_parser():
    p = argparse.ArgumentParser(
        prog="dat2txt",
        description="将 V2Ray/Xray 的 geosite 规则库 (dlc.dat / geosite.dat) 按分类导出为 TXT，每行一个域名。",
        epilog=EXAMPLES, formatter_class=_Formatter, add_help=False)
    p._optionals.title = "选项"
    p.add_argument("-h", "--help", action="help", help="显示帮助信息并退出")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}",
                   help="显示版本号并退出")
    p.add_argument("-d", "--dat", default=DEFAULT_DAT, metavar="FILE",
                   help=f"dat 文件路径（默认: {DEFAULT_DAT}）")
    sub = p.add_subparsers(dest="command", metavar="<子命令>", title="子命令")

    sp = sub.add_parser("list", aliases=["ls"], help="列出所有分类及规则数",
                        formatter_class=_Formatter,
                        epilog="示例:\n  dat2txt list\n  dat2txt list -k ads --sort count", add_help=False)
    _add_help(sp)
    sp.add_argument("-k", "--keyword", help="只显示名称包含该关键字的分类")
    sp.add_argument("--sort", choices=["file", "name", "count"], default="file",
                    help="排序方式: file=文件顺序(默认) name=名称 count=规则数降序")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("export", aliases=["ex"], help="导出分类到 <分类名>.TXT",
                        formatter_class=_Formatter,
                        epilog=("示例:\n"
                                "  dat2txt export cn google\n"
                                "  dat2txt export --all -o out\n"
                                "  dat2txt export google --attr cn\n"
                                "  dat2txt export category-ads-all --types domain,full,regexp\n\n"
                                "规则类型说明:\n"
                                "  domain   匹配该域名及其所有子域名（最常见）\n"
                                "  full     只匹配完全相同的域名\n"
                                "  regexp   正则表达式（不是域名，默认不导出）\n"
                                "  keyword  关键字匹配（默认不导出）\n\n"
                                "退出码: 0=成功  1=出错  2=部分分类不存在"), add_help=False)
    _add_help(sp)
    sp.add_argument("categories", nargs="*", metavar="分类",
                    help="一个或多个分类名，不区分大小写，如 cn google category-ads-all")
    sp.add_argument("-a", "--all", action="store_true", help="导出全部分类")
    sp.add_argument("-o", "--outdir", default=".", metavar="DIR", help="输出目录（默认: 当前目录）")
    sp.add_argument("-t", "--types", default="domain,full", metavar="T1,T2",
                    help="要导出的规则类型（默认: domain,full）")
    sp.add_argument("--attr", action="append", default=[], metavar="ATTR",
                    help="只保留带该标签的规则，如 --attr cn（可多次指定，需全部满足）")
    sp.add_argument("--exclude-attr", action="append", default=[], metavar="ATTR",
                    help="排除带该标签的规则，如 --exclude-attr ads（可多次指定）")
    sp.add_argument("-q", "--quiet", action="store_true", help="不逐个打印导出的文件")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("search", aliases=["s"], help="查询某个域名属于哪些分类",
                        formatter_class=_Formatter,
                        epilog="示例:\n  dat2txt search www.google.com\n  dat2txt search https://claude.ai/new", add_help=False)
    _add_help(sp)
    sp.add_argument("domain", help="要查询的域名或 URL")
    sp.set_defaults(func=cmd_search)
    return p


SUBCOMMANDS = {"list", "ls", "export", "ex", "search", "s"}


def _normalize_argv(argv):
    """兼容把 dat 文件写在子命令前面的写法: dat2txt dlc.dat list -> dat2txt -d dlc.dat list"""
    argv = list(argv)
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-d", "--dat"):
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        if a not in SUBCOMMANDS and (a.lower().endswith(".dat") or os.path.isfile(a)):
            argv[i:i + 1] = ["-d", a]
        break
    return argv


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(_normalize_argv(sys.argv[1:] if argv is None else argv))
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    try:
        args.func(args)
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:  # e.g. `dat2txt list | head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    return 0


if __name__ == "__main__":
    sys.exit(main())
