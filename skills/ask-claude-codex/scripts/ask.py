#!/usr/bin/env python3
"""Claude Code と Codex が、互いを CLI で呼び出して会話するためのスクリプト。

使い方:
  ask.py codex  [オプション] < 依頼文      Claude から Codex を呼ぶ
  ask.py claude [オプション] < 依頼文      Codex から Claude を呼ぶ

返答の最後に、同じ会話を続けるためのコマンドを出力する。
macOS 標準の python3 (3.9) で動く書き方にしている。
"""
import argparse
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid

DEFAULTS = {
    "codex": {"model": "gpt-6.3-astra", "effort": "low"},
    "claude": {"model": "claude-opus-5-6", "effort": "medium"},
}
NAMES = {"codex": "Codex", "claude": "Claude"}
CANDIDATES = {
    # ChatGPT アプリに同梱の CLI は PATH に入らないため、直接探す
    "codex": ["/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"],
    "claude": ["~/.local/bin/claude"],
}
# 呼ばれた側が相手を呼び返して、無限に往復するのを防ぐ
GUARD = "ASK_CLAUDE_CODEX_ACTIVE"

CLAUDE_READ_TOOLS = ["Read", "Grep", "Glob", "WebSearch", "WebFetch"]
CHROME = "mcp__claude-in-chrome__"
CHROME_VIEW_TOOLS = [CHROME + t for t in (
    "tabs_context_mcp", "tabs_create_mcp", "tabs_close_mcp", "navigate", "get_page_text",
    "read_page", "find", "read_console_messages", "read_network_requests")]
# 許可していないツールは元々拒否されるが、ユーザーやプロジェクトの設定で許可済みの場合にも拒否する
CHROME_ACT_TOOLS = [CHROME + t for t in (
    "computer", "form_input", "javascript_tool", "browser_batch", "file_upload", "upload_image")]

EXIT_FAILED, EXIT_USAGE, EXIT_NESTED, EXIT_TIMEOUT = 1, 2, 3, 124


def die(message, code=EXIT_USAGE):
    print("ask.py: " + message, file=sys.stderr)
    sys.exit(code)


def find_binary(target):
    found = shutil.which(target)
    for path in [found] + [os.path.expanduser(p) for p in CANDIDATES[target]]:
        if path and os.access(path, os.X_OK):
            return path
    die("{} の CLI が見つかりません".format(NAMES[target]), EXIT_FAILED)


def preamble(target, args):
    caller = NAMES["claude" if target == "codex" else "codex"]
    lines = ["あなたは {} から CLI 経由で相談を受けています。ユーザーは {} と会話しており、この返答は {} が読みます。"
             .format(caller, caller, caller),
             "- ask-claude-codex スキルなどで {} を呼び返さないでください。".format(caller),
             "- 確認したことと推測を区別し、根拠（ファイル名と行番号、URL など）を添えてください。",
             "- 情報が足りないときは、推測で進めずに質問を返してください。会話は続けられます。"]
    if args.work:
        lines.append("- 作業フォルダ内のファイルは編集できます。依頼の範囲だけを変更し、変更したファイルと確認結果を報告してください。"
                     "フォルダの外への書き込みとネットワークを使うコマンドは制限されています。必要なら自分で回避せず、報告してください。")
    else:
        lines.append("- 読み取り専用です。ファイルは変更せず、変更案は文章か diff で示してください。")
    if args.chrome:
        lines.append("- Chrome はユーザーがログインしたままです。閲覧だけにし、送信、投稿、購入、設定の変更はしないでください。"
                     "自分で開いたタブだけを、最後に閉じてください。")
    if args.chrome_act:
        lines.append("- Chrome はユーザーがログインしたままです。依頼文に書かれた操作だけを行い、それ以外の送信、投稿、購入、"
                     "設定の変更はしないでください。自分で開いたタブだけを、最後に閉じてください。")
    return "\n".join(lines) + "\n\n---\n\n"


def codex_command(binary, args):
    cmd = [binary, "exec", "--json", "--skip-git-repo-check",
           # 会話の再開時は、-C がないと前回のフォルダで作業してしまう
           "-m", args.model, "-C", args.cwd,
           "-s", "workspace-write" if args.work else "read-only",
           "-c", "model_reasoning_effort=" + json.dumps(args.effort),
           # 承認を求める操作は実行させない。自動承認でサンドボックスの外に出るのを防ぐ
           "-c", 'approval_policy="never"',
           # MCP、プラグイン、アプリ連携（メールなど）、フックはサンドボックスの外で動く。
           # 読み取り専用などの制限が崩れるので、ユーザー設定ごと読み込まない
           "--ignore-user-config", "--disable", "plugins", "--disable", "apps", "--disable", "computer_use",
           "--disable", "hooks",
           "-c", "sandbox_workspace_write.network_access=false",
           "-c", "sandbox_workspace_write.writable_roots=[]",
           "-c", 'web_search="live"']
    if args.session:
        cmd += ["resume", args.session]
    return cmd + ["-"]


def claude_command(binary, args, session):
    cmd = [binary, "-p", "--output-format", "json",
           "--model", args.model, "--effort", args.effort,
           "--strict-mcp-config", "--permission-prompts", "none"]
    allowed = CLAUDE_READ_TOOLS + ["Bash"]
    # Bash は OS のサンドボックス内だけで実行させる。プロジェクトの設定で許可済みのコマンドにも効く
    sandbox = {"enabled": True, "failIfUnavailable": True,
               "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False}
    if args.work:
        tools = allowed + ["ToolSearch", "Edit", "Write"]
        cmd += ["--permission-mode", "acceptEdits"]
    else:
        tools = allowed + ["ToolSearch"]
        # 一時フォルダまで禁止すると、成功したコマンドも終了コード 1 になる
        sandbox["filesystem"] = {"denyWrite": [os.path.expanduser("~"), args.cwd]}
        cmd += ["--permission-mode", "dontAsk"]
    # フックはサンドボックスの外で動くため、読み取り専用でもファイルを変更できてしまう
    settings = {"sandbox": sandbox, "disableAllHooks": True}
    cmd += ["--tools", ",".join(tools), "--settings", json.dumps(settings)]
    if args.chrome or args.chrome_act:
        cmd.append("--chrome")
        allowed += CHROME_VIEW_TOOLS if args.chrome else [CHROME + "*"]
        if args.chrome:
            cmd += ["--disallowedTools", ",".join(CHROME_ACT_TOOLS)]
    else:
        cmd.append("--no-chrome")
    cmd += ["--allowedTools", ",".join(allowed)]
    return cmd + (["--resume", session] if args.session else ["--session-id", session])


def parse_codex(stdout):
    session, error, answers, untagged = None, None, [], None
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "thread.started":
            session = event.get("thread_id")
        elif kind == "item.completed" and event.get("item", {}).get("type") == "agent_message":
            item = event["item"]
            if item.get("phase") in ("partial_answer", "final_answer"):
                answers.append(item.get("text") or "")
            elif not item.get("phase"):
                untagged = item.get("text")  # phase を出さないモデル。最後のメッセージを回答とみなす
        elif kind == "turn.failed":
            error = (event.get("error") or {}).get("message") or "turn.failed"
        elif kind == "error":
            error = event.get("message") or "error"
        elif kind == "turn.completed":
            error = None  # 途中のエラーから回復して完了した
    return session, "\n\n".join(answers) or untagged, error, []


def parse_claude(stdout):
    try:
        data = json.loads(stdout)
    except ValueError:
        return None, None, "Claude の返答を読み取れません", []
    if isinstance(data, list):
        data = next((d for d in reversed(data) if d.get("type") == "result"), {})
    reply, error = data.get("result"), None
    if data.get("is_error"):
        error = reply or "\n".join(data.get("errors") or []) or data.get("subtype") or "error"
    else:
        # バックグラウンド作業の後に追加のターンがあると、それまでの回答はこちらに入る
        reply = "\n\n".join([r for r in (data.get("earlier_results") or []) + [reply] if r])
    denied = sorted({d.get("tool_name", "?") for d in data.get("permission_denials") or []})
    return data.get("session_id"), reply, error, denied


def stop(proc):
    """相手の CLI と、その子プロセスをまとめて止める。CLI が終了済みでも、残った子プロセスを止める。"""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def run(cmd, prompt, cwd, timeout):
    """CLI を実行し、(stdout, stderr, 終了コード) を返す。時間切れなら終了コードは None。

    パイプで受け取ると、別グループに移った孫プロセスがパイプを閉じるまで待たされるため、一時ファイルを使う。
    """
    with tempfile.TemporaryFile() as fin, tempfile.TemporaryFile() as fout, tempfile.TemporaryFile() as ferr:
        fin.write(prompt.encode("utf-8"))
        fin.seek(0)
        proc = subprocess.Popen(cmd, cwd=cwd, env=dict(os.environ, **{GUARD: "1"}),
                                stdin=fin, stdout=fout, stderr=ferr, start_new_session=True)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            stop(proc)
        fout.seek(0)
        ferr.seek(0)
        return fout.read().decode("utf-8", "replace"), ferr.read().decode("utf-8", "replace"), code


def continue_command(args, session):
    parts = ["python3", os.path.abspath(__file__), args.target, "--session", session, "--cwd", args.cwd]
    for name in ("model", "effort"):
        if getattr(args, name) != DEFAULTS[args.target][name]:
            parts += ["--" + name, getattr(args, name)]
    return " ".join(shlex.quote(p) for p in parts)


def main():
    parser = argparse.ArgumentParser(description="Claude と Codex が CLI で互いを呼び出す。依頼文は標準入力で渡す。")
    parser.add_argument("target", choices=["codex", "claude"], help="呼び出す相手")
    parser.add_argument("--session", help="続ける会話の ID（前回の出力に表示される）")
    parser.add_argument("--cwd", default=os.getcwd(), help="作業フォルダ（既定: 現在のフォルダ）")
    parser.add_argument("--work", action="store_true", help="作業フォルダ内の編集を許可する（既定: 読み取り専用）")
    chrome = parser.add_mutually_exclusive_group()
    chrome.add_argument("--chrome", action="store_true", help="Claude に Chrome の閲覧を許可する")
    chrome.add_argument("--chrome-act", action="store_true", help="Claude に Chrome のクリックや入力も許可する")
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--timeout", type=int, default=540, help="秒（既定: 540）")
    args = parser.parse_args()

    if os.environ.get(GUARD):
        die("相手から呼ばれている最中なので、呼び返しはできません。自分で回答してください。", EXIT_NESTED)
    if args.target == "codex" and (args.chrome or args.chrome_act):
        die("CLI で呼び出した Codex はブラウザを使えません。ブラウザの確認は Claude が行い、結果を依頼文に含めてください。")
    args.cwd = os.path.realpath(os.path.expanduser(args.cwd))
    if not os.path.isdir(args.cwd):
        die("作業フォルダがありません: " + args.cwd)
    if args.session:
        try:
            uuid.UUID(args.session)
        except ValueError:
            die("--session には、前回の出力に表示された ID を指定してください")
    if sys.stdin.isatty():
        die("依頼文を標準入力で渡してください")
    prompt = sys.stdin.read().strip()
    if not prompt:
        die("依頼文が空です")
    args.model = args.model or DEFAULTS[args.target]["model"]
    args.effort = args.effort or DEFAULTS[args.target]["effort"]

    binary = find_binary(args.target)
    session = args.session
    if args.target == "codex":
        cmd = codex_command(binary, args)
    else:
        session = session or str(uuid.uuid4())
        cmd = claude_command(binary, args, session)

    for sig in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(sig) != signal.SIG_IGN:  # nohup で起動されたときは、無視する設定を保つ
            signal.signal(sig, lambda num, _: sys.exit(128 + num))
    stdout, stderr, code = run(cmd, preamble(args.target, args) + prompt, args.cwd, args.timeout)

    found, reply, error, denied = (parse_codex if args.target == "codex" else parse_claude)(stdout)
    session = found or session
    if code is None:
        error = "{} 秒で時間切れになりました。--timeout を延ばすか、依頼を小さく分けてください".format(args.timeout)
    elif code != 0 and not error:
        error = "終了コード {}".format(code)
    elif not reply and not error:
        error = "返答が空です"

    if reply and reply != error:
        print(reply)
    print("\n---")
    print("{} / {} / {} / {}".format(NAMES[args.target], args.model, args.effort,
                                     "編集可" if args.work else "読み取り専用"))
    if denied:
        print("権限がなく実行されなかったツール: " + ", ".join(denied))
    if session:
        print("会話を続けるコマンド（依頼文は標準入力。編集やChromeの許可は毎回指定）:\n  " + continue_command(args, session))
    if error:
        sys.stdout.flush()
        print("ask.py: 失敗: " + error, file=sys.stderr)
        if stderr.strip():
            print(stderr.strip()[-1500:], file=sys.stderr)
        sys.exit(EXIT_TIMEOUT if code is None else EXIT_FAILED)


if __name__ == "__main__":
    main()
