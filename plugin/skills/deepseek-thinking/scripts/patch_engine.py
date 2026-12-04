#!/usr/bin/env python3
"""DeepSeek Thinking — Codex 桌面端思考流补丁引擎（端口模式）。

职责只有一件事：让 webview.asar 保持在端口模式。

  * summary  撤销 4 项废弃的直连补丁，并确保 3 项基础 UI 补丁在位（幂等）
  * verify   只读检查补丁 / 版本 / config / 8787
  * rollback 从备份恢复 webview.asar
  * diagnose 打印锚点命中情况

所有改动均为等长替换，不改变 asar 内部偏移。

用法:
  sudo python3 patch_engine.py summary
         python3 patch_engine.py verify
  sudo python3 patch_engine.py rollback [--file 备份文件]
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


class Fail(Exception):
    pass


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

# ---- 基础补丁锚点（端口模式保留） ------------------------------------------
# 1) expand-default: 思考内容容器默认展开
EXPAND_OLD_VALUE = b'expanded:"8.75rem"'
EXPAND_NEW_VALUE = b'expanded:"none"   '          # 等长补齐
# 2) expand-default 的 useState 默认值
USE_STATE_OLD = b'[_,R]=(0,ev.useState)(!1)'
USE_STATE_NEW = b'[_,R]=(0,ev.useState)(!0)'
USE_STATE_LOOSE = b'(0,ev.useState)(!1)'
# 3) keep-reason: reasoning 归入 keep, 不塞进折叠 section
KEEP_PAT = b'case"reasoning":case"commandExecution"'
KEEP_NEW = b'/*!keep-reason*/case"commandExecution"'
# 4) reasoning-standalone: reasoning 作为独立块渲染
STAND_PAT = (b'case"user-input-response":case"user-message":case"browser-card":'
             b'case"worked-for":case"worktree-init":return u(e,"standalone");'
             b'case"reasoning":case"automation-update":')
STAND_NEW = (b'case"user-input-response":case"user-message":case"browser-card":'
             b'case"worked-for":case"worktree-init":case"reasoning":return u(e,"standalone");'
             b'case"automation-update":')

# ---- 直连补丁标记与反向锚点（仅用于撤销） ----------------------------------
# v1.1.0 起直连不再是安装路径。以下常量只服务于 summary 的反向等长替换，
# 不要在这里新增安装逻辑。
CONTENT_PAT = b'j[29]!==C.summary?(e=(0,b.W)(C.summary),j[29]=C.summary,j[30]=e)'
CONTENT_NEW = b'j[29]!==C.content?(e=(0,b.W)(C.content),j[29]=C.content,j[30]=e)'

PERSIST_EDITS = [
    (b'isCollapsed:!i&&(s??!l)', b'isCollapsed:!i&&(s??!1)'),
    (b'L=S?D:T', b'L=D/**/'),
    (b'(!(s=(l=j.content.trimStart()).match(/^\\*\\*([^\\n]*?)\\*\\*/))'
     b'?l.startsWith("**")?"":l:l.slice(s[0].length)).trimStart()',
     b'j.content.trimStart()/*!persist-raw*/' + b' ' * 80),
]
PERSIST_MARK = b'/*!persist-expanded*/'
PERSIST_RAW_MARK = b'/*!persist-raw*/'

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

HEADER_P_V106 = b'P=!1&&!!T'
HEADER_P_NEW = b'P=!S&&!!T'
HEADER_F_RAW = b'F=S?!!D&&(null==M||"resumed"===M):_'
HEADER_F_NEW = b'F=S?!!1:_/*!persist-expanded*/' + b' ' * 5
HEADER_D_RAW = b'd=S&&D!==j.content.trimStart()?(0,nb._U)(j.content):null'
HEADER_D_NEW = b'd=(0,nb._U)(j.content)' + b' ' * 34

# (已打上的直连形态, 原始形态)
REVERT_PAIRS = [
    ("reasoning-content", [(CONTENT_NEW, CONTENT_PAT)]),
    ("reasoning-persist", [(new, old) for old, new in PERSIST_EDITS]),
    ("reasoning-persist-v2", [(ROLE_KEEP_NEW, ROLE_KEEP_OLD),
                              (COLLAPSE_NEW, COLLAPSE_OLD),
                              (RAW_STREAM_NEW, RAW_STREAM_OLD)]),
    ("reasoning-header-toggle", [(HEADER_F_NEW, HEADER_F_RAW),
                                 (HEADER_D_NEW, HEADER_D_RAW),
                                 (HEADER_P_NEW, HEADER_P_V106)]),
]

# 撤销完成后应当消失的所有标记
DIRECT_MARKS = (CONTENT_NEW, PERSIST_RAW_MARK, ROLE_KEEP_NEW,
                COLLAPSE_NEW, RAW_STREAM_NEW,
                HEADER_F_NEW, HEADER_D_NEW, HEADER_P_NEW)

for _old, _new in PERSIST_EDITS + [(CONTENT_PAT, CONTENT_NEW),
                                   (ROLE_KEEP_OLD, ROLE_KEEP_NEW),
                                   (COLLAPSE_OLD, COLLAPSE_NEW),
                                   (RAW_STREAM_OLD, RAW_STREAM_NEW),
                                   (HEADER_F_RAW, HEADER_F_NEW),
                                   (HEADER_D_RAW, HEADER_D_NEW),
                                   (HEADER_P_V106, HEADER_P_NEW)]:
    assert len(_old) == len(_new), (_old, len(_old), len(_new))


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


# ---------------------------------------------------------------- base patches
def plan_expand(data, table, data_off):
    """expand-default: 容器默认展开。"""
    if EXPAND_NEW_VALUE in data and USE_STATE_NEW in data:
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
    """keep-reason: reasoning 留在 keep 组。"""
    if KEEP_NEW in data:
        return None, "already"
    n = data.count(KEEP_PAT)
    if n != 1:
        raise Fail(f'锚点 case"reasoning":case"commandExecution" 命中 {n} 处')
    return [(data.find(KEEP_PAT), KEEP_NEW)], "ok"


def plan_standalone(data, table, data_off):
    """reasoning-standalone: reasoning 独立渲染。"""
    if STAND_NEW in data:
        return None, "already"
    n = data.count(STAND_PAT)
    if n != 1:
        raise Fail(f"standalone 锚点命中 {n} 处")
    return [(data.find(STAND_PAT), STAND_NEW)], "ok"


BASE_PATCHES = (("expand-default", plan_expand),
                ("keep-reason", plan_keep),
                ("reasoning-standalone", plan_standalone))


# ---------------------------------------------------------------- apply / revert
def cmd_summary(args):
    """幂等：撤销直连补丁 + 确保基础补丁在位。"""
    if not os.access(os.path.dirname(args.asar) or ".", os.W_OK):
        print(f"[!] 没有写入权限: {os.path.dirname(args.asar)}")
        print("    请用: sudo python3 " + os.path.abspath(__file__) + " summary")
        return 1

    asar = args.asar
    data = open(asar, "rb").read()
    header, data_off = read_asar_header(asar)
    table = file_table(header)

    plans, report = [], {}

    # 1) 撤销 4 项直连专用补丁
    for name, pairs in REVERT_PAIRS:
        touched = False
        for on, off in pairs:
            if on not in data:
                continue
            n = data.count(on)
            if n != 1:
                raise Fail(f"{name} 反向锚点命中 {n} 处")
            plans.append((data.find(on), off))
            touched = True
        report[name] = "reverted" if touched else "absent"

    # 2) 确保 3 项基础补丁在位（升级后可能缺失）
    for name, fn in BASE_PATCHES:
        try:
            edits, status = fn(data, table, data_off)
        except Fail as e:
            raise Fail(f"{name}: {e}")
        report[name] = status
        if edits:
            plans.extend(edits)

    if not plans:
        print("[skip] 已是端口模式 (4 项已撤销, 3 项基础补丁在位)")
        return 0

    # 等长 + 不重叠校验
    spans = sorted((pos, pos + len(rep)) for pos, rep in plans)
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
          and not any(mark in chk for mark in DIRECT_MARKS)
          and b"/*!keep-reason*/" in chk
          and STAND_NEW in chk
          and EXPAND_NEW_VALUE in chk
          and USE_STATE_NEW in chk)
    if not ok:
        shutil.copy2(bak, asar)
        print("[error] 校验失败, 已自动恢复备份")
        return 1

    try:
        os.makedirs(STATE_DIR, exist_ok=True)
    except OSError:
        pass
    state = {
        "app_version": ver,
        "mode": "summary",
        "patched_at": ts,
        "asar": asar,
        "sha256": hashlib.sha256(chk).hexdigest(),
        "patches": report,
    }
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"[warn] 状态文件写入失败: {e}")

    # 备份轮转, 只留最近 N 份
    baks = sorted(
        (p for p in os.listdir(BACKUP_DIR) if p.endswith(".bak")),
        key=lambda p: os.path.getmtime(os.path.join(BACKUP_DIR, p)),
        reverse=True)
    for old in baks[KEEP_BACKUPS:]:
        os.remove(os.path.join(BACKUP_DIR, old))

    print("[result]")
    for k, v in report.items():
        print(f"  {k:<26} {v}")
    print("[ok] 端口模式就绪。请完全退出 Codex 再打开。")
    return 0


def verify(args):
    asar = args.asar
    rc = 0
    rows = []

    try:
        state = json.load(open(STATE_FILE, encoding="utf-8"))
    except Exception:
        state = {}
    summary_mode = state.get("mode") == "summary"

    def mark(name, ok, detail="", off_ok=False):
        nonlocal rc
        if off_ok:
            rows.append((name, "OFF", detail))
            return
        rows.append((name, "OK" if ok else "MISS", detail))
        if not ok:
            rc = 2

    data = open(asar, "rb").read()
    mark("expand-default",
         EXPAND_NEW_VALUE in data and USE_STATE_NEW in data)
    mark("keep-reason", b"/*!keep-reason*/" in data)
    mark("reasoning-standalone", STAND_NEW in data)

    content_on = CONTENT_NEW in data
    persist_on = PERSIST_RAW_MARK in data and b"isCollapsed:!i&&(s??!1)" in data
    v2_on = (ROLE_KEEP_NEW in data and COLLAPSE_NEW in data
             and RAW_STREAM_NEW in data)
    header_on = (HEADER_F_NEW in data and HEADER_D_NEW in data
                 and HEADER_P_NEW in data)
    mark("reasoning-content", content_on, "直连补丁, 应撤销",
         off_ok=summary_mode and not content_on)
    mark("reasoning-persist", persist_on, "直连补丁, 应撤销",
         off_ok=summary_mode and not persist_on)
    mark("reasoning-persist-v2", v2_on, "直连补丁, 应撤销",
         off_ok=summary_mode and not v2_on)
    mark("reasoning-header-toggle", header_on, "直连补丁, 应撤销",
         off_ok=summary_mode and not header_on)

    cur_ver = read_meta_version(asar)
    if not state.get("app_version"):
        rows.append(("version", "N/A", f"no state, now={cur_ver}"))
    else:
        same = state.get("app_version") == cur_ver
        mark("version", same, f"state={state.get('app_version')} now={cur_ver}")
        if not same:
            print(f"[!] Codex 版本已变化 ({state.get('app_version')} -> {cur_ver}), "
                  "请重新运行 summary")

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
    mark("proxy-8787", "8787" in cfg and port_ok,
         "" if port_ok else "bridge 未启动")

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
    print("原始锚点 (count=0 且 verify 为 OK, 说明补丁已生效):")
    for label, needle in (("expanded", EXPAND_OLD_VALUE),
                          ("useState", USE_STATE_OLD),
                          ("keep", KEEP_PAT),
                          ("standalone", STAND_PAT)):
        n = data.count(needle)
        print(f"  {label:<10} count={n}")
        if n == 1:
            owner = find_owner(table, data_off, data.find(needle))
            print(f"             in {owner}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["summary", "verify", "rollback", "diagnose"])
    ap.add_argument("--asar", default=None)
    ap.add_argument("--file", help="rollback 指定备份文件")
    args = ap.parse_args()
    try:
        if not args.asar:
            args.asar = detect_asar()
        return {"summary": cmd_summary, "verify": verify,
                "rollback": rollback, "diagnose": diagnose}[args.cmd](args)
    except Fail as e:
        print(f"[abort] {e}")
        print("[hint] 运行 diagnose 查看锚点命中情况; 若锚点消失, 需要针对新版本人工定位。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
