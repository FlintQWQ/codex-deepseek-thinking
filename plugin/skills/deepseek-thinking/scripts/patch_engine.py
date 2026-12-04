#!/usr/bin/env python3
"""DeepSeek Thinking — Codex 桌面端思考流补丁引擎。

特性:
  * 幂等: 已打过则跳过
  * 可重定位: 不依赖固定 offset, 全文件按语义 pattern 搜索
  * 等长替换: 不改变 asar 内部偏移
  * 升级感知: 比对版本号/哈希, 提示重新打补丁
  * 备份保留最近 N 份, 支持一键回滚

用法:
  sudo python3 patch_engine.py install
         python3 patch_engine.py verify
  sudo python3 patch_engine.py rollback [备份文件]
         python3 patch_engine.py diagnose
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import time

# 跨平台候选路径; 也可用 CODEX_WEBVIEW_ASAR 覆盖
ASAR_CANDIDATES = [
    os.environ.get("CODEX_WEBVIEW_ASAR"),
    "/usr/lib/chatgpt/resources/webview.asar",
    "/opt/chatgpt/resources/webview.asar",
    "/usr/lib/codex/resources/webview.asar",
    "/opt/codex/resources/webview.asar",
    "/Applications/ChatGPT.app/Contents/Resources/webview.asar",
    "/Applications/Codex.app/Contents/Resources/webview.asar",
    os.path.expandvars(
        r"%LOCALAPPDATA%\Programs\ChatGPT\resources\webview.asar"),
    os.path.expandvars(
        r"%LOCALAPPDATA%\Programs\Codex\resources\webview.asar"),
]


def detect_asar():
    for p in ASAR_CANDIDATES:
        if p and os.path.isfile(p):
            return p
    raise Fail("未找到 webview.asar, 请用 --asar 或 CODEX_WEBVIEW_ASAR 指定")


def meta_path(asar):
    d = os.path.dirname(asar)
    for name in ("linux-package-metadata.json", "package.json"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return ""
def _user_data_dir():
    if os.name == "nt":
        base = (os.environ.get("LOCALAPPDATA")
                or os.environ.get("APPDATA")
                or os.path.expanduser("~"))
        return os.path.join(base, "codex-thinking")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/codex-thinking")
    return "/var/lib/codex-thinking"


def _backup_dir():
    if os.name == "nt":
        base = (os.environ.get("LOCALAPPDATA")
                or os.environ.get("APPDATA")
                or os.path.expanduser("~"))
        return os.path.join(base, "codex-thinking", "backups")
    if sys.platform == "darwin":
        return os.path.expanduser(
            "~/Library/Application Support/codex-thinking/backups")
    return "/var/backups/codex-thinking"


STATE_DIR = os.environ.get("CODEX_THINKING_STATE", _user_data_dir())
STATE_FILE = os.path.join(STATE_DIR, "state.json")
BACKUP_DIR = os.environ.get("CODEX_THINKING_BACKUP", _backup_dir())
KEEP_BACKUPS = 2

# ---- 语义锚点 (升级后只要这些字符串还在, 脚本就能自动重定位) ----------------
ANCHOR_EXPAND = re.compile(rb'expanded:"[0-9.]+rem"')
EXPAND_OLD_VALUE = b'expanded:"8.75rem"'
EXPAND_NEW_VALUE = b'expanded:"none"   '          # 等长补齐
USE_STATE_OLD = b'[_,R]=(0,ev.useState)(!1)'
USE_STATE_NEW = b'[_,R]=(0,ev.useState)(!0)'
USE_STATE_LOOSE = b'(0,ev.useState)(!1)'

KEEP_PAT = b'case"reasoning":case"commandExecution"'
KEEP_NEW = b'/*!keep-reason*/case"commandExecution"'

STAND_PAT = (b'case"user-input-response":case"user-message":case"browser-card":'
             b'case"worked-for":case"worktree-init":return u(e,"standalone");'
             b'case"reasoning":case"automation-update":')

# 第五项: 让 UI 读 reasoning 的原始 content 而不是 summary。
# 两者同为 string[]，"summary" 与 "content" 等长, 可等长替换。
# 这样即使上游不发 reasoning_summary_*（只发 reasoning_text_*），
# 也不需要本地代理, 直连即可流式显示。
CONTENT_PAT = b'j[29]!==C.summary?(e=(0,b.W)(C.summary),j[29]=C.summary,j[30]=e)'
CONTENT_NEW = b'j[29]!==C.content?(e=(0,b.W)(C.content),j[29]=C.content,j[30]=e)' 
STAND_NEW = (b'case"user-input-response":case"user-message":case"browser-card":'
             b'case"worked-for":case"worktree-init":case"reasoning":return u(e,"standalone");'
             b'case"automation-update":')


# 第六项: 让每一段 reasoning 都常驻展开, 内容用原始 content 全文.
# 1) SISf.P 默认不再自动折叠 (persistedCollapsed 仍可手动折叠)
# 2) nC 中完成态不再把整段收成一行标题
# 3) 内容容器 expanded 恒为真
# 4) 渲染文本改用未经摘要处理的原始 content
# 全部等长替换, 使用注释补齐长度, 不改变 asar 偏移。
PERSIST_EDITS = [
    (b'isCollapsed:!i&&(s??!l)', b'isCollapsed:!i&&(s??!1)'),
    (b'L=S?D:T', b'L=D/**/'),
    (b'(!(s=(l=j.content.trimStart()).match(/^\\*\\*([^\\n]*?)\\*\\*/))'
     b'?l.startsWith("**")?"":l:l.slice(s[0].length)).trimStart()',
     b'j.content.trimStart()/*!persist-raw*/' + b' ' * 80),
]
PERSIST_MARK = b'/*!persist-expanded*/'
PERSIST_RAW_MARK = b'/*!persist-raw*/'

# 第八项 (v1.0.7): 恢复完成态的 Thought 标题头与折叠菜单.
#  - P 恢复 !S&&!!T: 完成态给 header 挂 externalDisclosure, 可点击展开/折叠
#  - F 改为 S?!!1:_: 流式恒展开, 完成态跟随用户 toggle (_ 初始 true)
#  - d 恢复无条件 _U: 让 header 在完成态拿到标题, O=true 才会渲染
HEADER_P_V106 = b'P=!1&&!!T'
HEADER_P_NEW = b'P=!S&&!!T'
HEADER_F_v106 = b'F=!!1/*!persist-expanded*/' + b' ' * 9
HEADER_F_RAW = b'F=S?!!D&&(null==M||"resumed"===M):_'
HEADER_F_NEW = b'F=S?!!1:_/*!persist-expanded*/' + b' ' * 5
HEADER_D_v106 = b'd=S?(0,nb._U)(j.content):null' + b' ' * 27
HEADER_D_RAW = b'd=S&&D!==j.content.trimStart()?(0,nb._U)(j.content):null'
HEADER_D_NEW = b'd=(0,nb._U)(j.content)' + b' ' * 34
for _pair in ((HEADER_F_RAW, HEADER_F_NEW), (HEADER_D_RAW, HEADER_D_NEW),
              (HEADER_F_v106, HEADER_F_NEW), (HEADER_D_v106, HEADER_D_NEW)):
    assert len(_pair[0]) == len(_pair[1]), (_pair[0], len(_pair[0]), len(_pair[1]))

# 第七项 (v1.0.6): 解决 "第二段出现后前几段消失 / 回答完成后展开流消失".
# a) k4 的 role 判定：reasoning 永远归为 keep，不再在回合结束后变成 work/fold，
#    从而不会被塞进可折叠的 disclosure section.
# b) 忽略上层传入的 persistedCollapsed（历史 turn 默认折叠），只保留本会话内
#    用户手动 toggle 的本地状态.
# c) 流式阶段直接显示原始 content，不再用 k2 剥掉开头标题；否则新一段开始时
#    旧段可能因为只剩标题而被剥成空串.
ROLE_KEEP_OLD = (
    b'function(e,t,n){var a;if("standalone"===e.kind){let t=e.item.item;'
    b'if("worked-for"===t.type)return null;let a=p(t);if(null!=a)return a;'
    b'if(h(t,n))return"keep"}return(a=t,n.isTurnInProgress&&a)?"keep":"work"}'
)
ROLE_KEEP_NEW = (
    b'function(e,t,n){if("standalone"===e.kind){let t=e.item.item;'
    b'if("worked-for"==t.type)return null;let a=p(t);if(a)return a;'
    b'if(h(t,n)||"reasoning"==t.type)return"keep"}return n.isTurnInProgress?"keep":"work"}'
)
COLLAPSE_OLD = b'ex=U??er;'
COLLAPSE_NEW = b'ex=er;   '
RAW_STREAM_OLD = b'r=S?"":(0,nb.k2)(j.content)'
RAW_STREAM_NEW = b'r=S?"":j.content/*raw*/    '
V106_MARK = b'/*raw*/'


class Fail(Exception):
    pass


# ---------------------------------------------------------------- asar helpers
def read_asar_header(path):
    with open(path, "rb") as f:
        head = f.read(16)
        if len(head) < 16:
            raise Fail("asar 文件过短, 不是有效 asar")
        header_size = struct.unpack("<I", head[4:8])[0]
        f.seek(8)
        raw = f.read(header_size)
    # pickle: [payload_size][string_len][padded_str_len][json...]
    json_len = struct.unpack("<I", raw[4:8])[0]
    header = json.loads(raw[8:8 + json_len].decode("utf-8"))
    return header, 8 + header_size


def walk_files(node, prefix=""):
    for name, meta in node.get("files", {}).items():
        p = f"{prefix}/{name}" if prefix else name
        if "files" in meta:
            yield from walk_files(meta, p)
        else:
            yield p, int(meta.get("offset", 0)), int(meta.get("size", 0))


def file_table(header):
    return list(walk_files(header))


def find_owner(table, data_off, pos):
    """返回包含绝对偏移 pos 的文件路径。"""
    for p, off, size in table:
        if data_off + off <= pos < data_off + off + size:
            return p
    return None


def read_meta_version(asar=None):
    p = meta_path(asar or "")
    try:
        with open(p, "r", encoding="utf-8") as f:
            j = json.load(f)
        return j.get("version") or j.get("appVersion")
    except Exception:
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- patch logic
def plan_expand(data, table, data_off):
    if b'expanded:"none"' in data and b"useState(!0)" in data:
        return None, "already"
    if EXPAND_OLD_VALUE not in data:
        raise Fail('未找到锚点 expanded:"8.75rem"')
    anchor = data.find(EXPAND_OLD_VALUE)
    owner = find_owner(table, data_off, anchor)
    if not owner:
        raise Fail("无法定位 expanded 锚点所属文件")

    start = data_off + dict((p, o) for p, o, s in table)[owner]
    end = start + dict((p, s) for p, o, s in table)[owner]
    seg = data[start:end]

    pos = seg.find(USE_STATE_OLD)
    if pos < 0:
        loose = [m.start() for m in re.finditer(re.escape(USE_STATE_LOOSE), seg)]
        if len(loose) != 1:
            raise Fail(
                f"在 {owner} 中 useState(!1) 命中 {len(loose)} 处, 需人工定位")
        pos = loose[0]
        rep = USE_STATE_LOOSE.replace(b"(!1)", b"(!0)")
    else:
        rep = USE_STATE_NEW
    return [(start + pos, rep), (anchor, EXPAND_NEW_VALUE)], f"ok ({owner})"


def plan_keep(data, table, data_off):
    if KEEP_NEW in data:
        return None, "already"
    n = data.count(KEEP_PAT)
    if n != 1:
        raise Fail(f'锚点 case"reasoning":case"commandExecution" 命中 {n} 处')
    return [(data.find(KEEP_PAT), KEEP_NEW)], "ok"


def plan_standalone(data, table, data_off):
    if STAND_NEW in data:
        return None, "already"
    n = data.count(STAND_PAT)
    if n != 1:
        raise Fail(f"standalone 锚点命中 {n} 处")
    return [(data.find(STAND_PAT), STAND_NEW)], "ok"


def plan_persist(data, table, data_off):
    edits = []
    for old, new in PERSIST_EDITS:
        if new in data:
            continue
        n = data.count(old)
        if n != 1:
            raise Fail(f"persist 锚点 {old[:40]!r} 命中 {n} 处")
        if len(old) != len(new):
            raise Fail(f"persist 锚点长度不一致: {old[:30]!r}")
        edits.append((data.find(old), new))
    if not edits:
        return None, "already"
    return edits, "ok"


def plan_header(data, table, data_off):
    if HEADER_F_NEW in data and HEADER_D_NEW in data and HEADER_P_NEW in data:
        return None, "already"
    edits = []
    for olds, label in (((HEADER_F_v106, HEADER_F_RAW), "F"),
                        ((HEADER_D_v106, HEADER_D_RAW), "D")):
        for old in olds:
            if old in data:
                n = data.count(old)
                if n != 1:
                    raise Fail(f"header 补丁 {label} 锚点命中 {n} 处")
                edits.append((data.find(old), HEADER_F_NEW if label == "F" else HEADER_D_NEW))
                break
        else:
            raise Fail(f"header 补丁未找到 {label} 锚点 (v1.0.6 或原始形态)")
    if HEADER_P_V106 in data:
        n = data.count(HEADER_P_V106)
        if n != 1:
            raise Fail(f"header 补丁 P 锚点命中 {n} 处")
        edits.append((data.find(HEADER_P_V106), HEADER_P_NEW))
    return edits, "ok"


def plan_v106(data, table, data_off):
    if (ROLE_KEEP_NEW in data and COLLAPSE_NEW in data
            and RAW_STREAM_NEW in data):
        return None, "already"
    if V106_MARK in data or ROLE_KEEP_NEW in data or COLLAPSE_NEW in data:
        raise Fail("v1.0.6 补丁只打了一部分, 请先 rollback")
    edits = []
    for old, new in ((ROLE_KEEP_OLD, ROLE_KEEP_NEW),
                     (COLLAPSE_OLD, COLLAPSE_NEW),
                     (RAW_STREAM_OLD, RAW_STREAM_NEW)):
        n = data.count(old)
        if n != 1:
            raise Fail(f"v1.0.6 锚点 {old[:40]!r} 命中 {n} 处")
        if len(old) != len(new):
            raise Fail(f"v1.0.6 锚点长度不一致: {old[:30]!r}")
        edits.append((data.find(old), new))
    return edits, "ok"


def plan_content(data, table, data_off):
    if CONTENT_NEW in data:
        return None, "already"
    n = data.count(CONTENT_PAT)
    if n != 1:
        raise Fail(f"reasoning-content 锚点命中 {n} 处")
    return [(data.find(CONTENT_PAT), CONTENT_NEW)], "ok"


def apply(args):
    if not os.access(os.path.dirname(args.asar) or ".", os.W_OK):
        print(f"[!] 没有写入权限: {os.path.dirname(args.asar)}")
        print("    请用: sudo python3 " + os.path.abspath(__file__) + " install")
        return 1
    asar = args.asar
    data = open(asar, "rb").read()
    header, data_off = read_asar_header(asar)
    table = file_table(header)

    plans, report = [], {}
    for name, fn in (("expand", plan_expand), ("keep", plan_keep),
                     ("standalone", plan_standalone),
                     ("reasoning-content", plan_content),
                     ("persist", plan_persist),
                     ("reasoning-persist-v2", plan_v106),
                     ("reasoning-header-toggle", plan_header)):
        edits, status = fn(data, table, data_off)
        report[name] = status
        if edits:
            plans.extend(edits)

    if not plans:
        print("[skip] 八项补丁均已存在, 无需改动")
        return 0

    # 等长 + 不重叠校验
    spans = []
    for pos, rep in plans:
        spans.append((pos, pos + len(rep)))
    spans.sort()
    for (a1, b1), (a2, b2) in zip(spans, spans[1:]):
        if b1 > a2:
            raise Fail("补丁区间重叠, 拒绝写入")

    ts = time.strftime("%Y%m%d-%H%M%S")
    ver = read_meta_version(asar) or "unknown"
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bak = os.path.join(BACKUP_DIR, f"webview.asar.{ver}.{ts}.bak")
    shutil.copy2(asar, bak)
    print(f"[backup] {bak}")

    with open(asar, "r+b") as f:
        for pos, rep in plans:
            f.seek(pos)
            f.write(rep)
        f.flush()
        os.fsync(f.fileno())

    # 写回校验
    chk = open(asar, "rb").read()
    ok = (len(chk) == len(data)
          and b"/*!keep-reason*/" in chk
          and STAND_NEW in chk
          and CONTENT_NEW in chk
          and PERSIST_MARK in chk
          and PERSIST_RAW_MARK in chk
          and ROLE_KEEP_NEW in chk
          and COLLAPSE_NEW in chk
          and RAW_STREAM_NEW in chk
          and HEADER_F_NEW in chk
          and HEADER_D_NEW in chk
          and HEADER_P_NEW in chk
          and b'expanded:"none"' in chk)
    if not ok:
        shutil.copy2(bak, asar)
        print("[error] 校验失败, 已自动回滚。")
        return 1

    try:
        os.makedirs(STATE_DIR, exist_ok=True)
    except OSError:
        pass
    state = {
        "app_version": ver,
        "patched_at": ts,
        "asar": asar,
        "sha256": hashlib.sha256(chk).hexdigest(),
        "patches": {k: ("applied" if v.startswith("ok") else v)
                    for k, v in report.items()},
    }
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"[warn] 状态文件写入失败: {e}")

    # 清理旧备份
    baks = sorted(
        (p for p in os.listdir(BACKUP_DIR) if p.endswith(".bak")),
        key=lambda p: os.path.getmtime(os.path.join(BACKUP_DIR, p)),
        reverse=True)
    for old in baks[KEEP_BACKUPS:]:
        os.remove(os.path.join(BACKUP_DIR, old))

    print("[result]")
    for k, v in report.items():
        print(f"  {k:<26} {v}")
    print("[ok] 补丁已写入。请完全退出 Codex 再打开。")
    return 0


def verify(args):
    asar = args.asar
    rc = 0
    rows = []

    def mark(name, ok, detail=""):
        nonlocal rc
        rows.append((name, "OK" if ok else "MISS", detail))
        if not ok:
            rc = 2

    data = open(asar, "rb").read()
    mark("expand-default", b'expanded:"none"' in data and b"useState(!0)" in data)
    mark("keep-reason", b"/*!keep-reason*/" in data)
    mark("reasoning-standalone", STAND_NEW in data)
    mark("reasoning-content", CONTENT_NEW in data)
    mark("reasoning-persist",
         PERSIST_MARK in data and PERSIST_RAW_MARK in data)
    mark("reasoning-persist-v2",
         ROLE_KEEP_NEW in data and COLLAPSE_NEW in data and RAW_STREAM_NEW in data)
    mark("reasoning-header-toggle",
         HEADER_F_NEW in data and HEADER_D_NEW in data and HEADER_P_NEW in data)

    try:
        state = json.load(open(STATE_FILE, encoding="utf-8"))
    except Exception:
        state = {}
    cur_ver = read_meta_version(asar)
    if not state.get("app_version"):
        # 首次使用/旧版脚本打的补丁：没有基线，改为由哈希兜底
        rows.append(("version", "N/A", f"no state, now={cur_ver}"))
    else:
        same = state.get("app_version") == cur_ver
        mark("version", same, f"state={state.get('app_version')} now={cur_ver}")
        if not same:
            print(f"[!] Codex 版本已变化 ({state.get('app_version')} -> {cur_ver}), "
                  "请重新运行 install")

    try:
        with open(os.path.expanduser("~/.codex/config.toml"), encoding="utf-8") as f:
            cfg = f.read()
    except Exception:
        cfg = ""
    mark("config", "show_raw_agent_reasoning = true" in cfg
         and "hide_agent_reasoning = false" in cfg)

    import socket
    s = socket.socket()
    s.settimeout(0.5)
    port_ok = s.connect_ex(("127.0.0.1", 8787)) == 0
    s.close()
    if "8787" in cfg:
        mark("proxy-8787", port_ok)
    elif port_ok:
        rows.append(("proxy-8787", "N/A", "direct mode, port idle"))
    else:
        rows.append(("proxy-8787", "N/A", "direct mode"))

    width = max(len(r[0]) for r in rows)
    for name, st, detail in rows:
        print(f"  {name:<{width}}  {st:<4} {detail}")
    return rc


def rollback(args):
    if os.geteuid() != 0:
        print("[!] 需要 root: sudo python3 " + os.path.abspath(__file__) + " rollback")
        return 1
    if args.file:
        src = args.file
    else:
        if not os.path.isdir(BACKUP_DIR):
            print("[abort] 没有备份目录")
            return 1
        cand = sorted(
            (os.path.join(BACKUP_DIR, p) for p in os.listdir(BACKUP_DIR)
             if p.endswith(".bak")), key=os.path.getmtime, reverse=True)
        if not cand:
            print("[abort] 没有可用备份")
            return 1
        src = cand[0]
    print(f"[rollback] {src} -> {args.asar}")
    shutil.copy2(src, args.asar)
    print("[ok] 已恢复, 请重启 Codex。")
    return 0


def diagnose(args):
    data = open(args.asar, "rb").read()
    header, data_off = read_asar_header(args.asar)
    table = file_table(header)
    print(f"asar: {args.asar}")
    print(f"version: {read_meta_version(args.asar)}")
    print(f"size: {len(data)}  data_offset: {data_off}  files: {len(table)}")
    for label, needle in (("expanded", EXPAND_OLD_VALUE),
                          ("useState", USE_STATE_OLD),
                          ("keep", KEEP_PAT),
                          ("standalone", STAND_PAT),
                          ("content", CONTENT_PAT)):
        n = data.count(needle)
        print(f"  {label:<10} count={n}")
        if n == 1:
            owner = find_owner(table, data_off, data.find(needle))
            print(f"             in {owner}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["install", "verify", "rollback", "diagnose"])
    ap.add_argument("--asar", default=None)
    ap.add_argument("--file", help="rollback 指定备份文件")
    args = ap.parse_args()
    try:
        if not args.asar:
            args.asar = detect_asar()
        return {"install": apply, "verify": verify,
                "rollback": rollback, "diagnose": diagnose}[args.cmd](args)
    except Fail as e:
        print(f"[abort] {e}")
        print("[hint] 运行 diagnose 查看锚点命中情况; 若锚点消失, 需要针对新版本人工定位。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
