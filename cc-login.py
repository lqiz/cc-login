#!/usr/bin/env python3.11
"""cc-login — Claude Code 账号切换菜单栏 App"""

import rumps
import json
import subprocess
import os

ACCOUNTS_DIR = os.path.expanduser("~/.claude/accounts")
CLAUDE_JSON  = os.path.expanduser("~/.claude.json")
KS           = "Claude Safe Storage"
KA           = "Claude Key"
CRED_SVC     = "cc-login-credentials"

os.makedirs(ACCOUNTS_DIR, exist_ok=True)


# ── Keychain helpers ──────────────────────────────────────────────────────────

def keychain_get(service, account):
    r = subprocess.run(
        ["security", "find-generic-password", "-s", service, "-a", account, "-w"],
        capture_output=True, text=True
    )
    return r.stdout.strip() if r.returncode == 0 else ""

def keychain_set(service, account, password):
    subprocess.run(
        ["security", "delete-generic-password", "-s", service, "-a", account],
        capture_output=True
    )
    subprocess.run(
        ["security", "add-generic-password", "-A",
         "-s", service, "-a", account, "-w", password],
        capture_output=True
    )


# ── Account helpers ───────────────────────────────────────────────────────────

def current_email():
    try:
        with open(CLAUDE_JSON, encoding='utf-8') as f:
            return json.load(f).get("oauthAccount", {}).get("emailAddress", "")
    except Exception:
        return ""

def list_accounts():
    """返回所有已保存的账号名（有对应 .token + .json 的文件名）"""
    names = []
    for fn in sorted(os.listdir(ACCOUNTS_DIR)):
        if fn.endswith(".json") and fn != "current.json":
            name = fn[:-5]
            if os.path.exists(os.path.join(ACCOUNTS_DIR, f"{name}.token")):
                names.append(name)
    return names

def account_email(name):
    path = os.path.join(ACCOUNTS_DIR, f"{name}.json")
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f).get("emailAddress", "")
    except Exception:
        return ""

def current_account_name():
    """返回与当前登录邮箱匹配的账号名"""
    cur = current_email()
    for name in list_accounts():
        if account_email(name) == cur:
            return name
    return ""

def do_switch(name):
    token_path = os.path.join(ACCOUNTS_DIR, f"{name}.token")
    info_path  = os.path.join(ACCOUNTS_DIR, f"{name}.json")
    try:
        with open(token_path, encoding='utf-8') as f:
            token = f.read().strip()
        with open(info_path, encoding='utf-8') as f:
            oauth = json.load(f)
        keychain_set(KS, KA, token)
        cur_path = os.path.join(ACCOUNTS_DIR, "current.token")
        with open(cur_path, "w", encoding='utf-8') as f:
            f.write(token)
        os.chmod(cur_path, 0o600)
        with open(CLAUDE_JSON, encoding='utf-8') as f:
            d = json.load(f)
        d["oauthAccount"] = oauth
        with open(CLAUDE_JSON, "w", encoding='utf-8') as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
        return True, oauth.get("emailAddress", name)
    except Exception as e:
        return False, str(e)

def do_save(name):
    """把当前登录状态保存为指定账号名"""
    token = keychain_get(KS, KA)
    if not token:
        return False, "未找到登录 token，请先 claude login"
    try:
        with open(CLAUDE_JSON, encoding='utf-8') as f:
            d = json.load(f)
        oauth = d.get("oauthAccount", {})
        token_path = os.path.join(ACCOUNTS_DIR, f"{name}.token")
        info_path  = os.path.join(ACCOUNTS_DIR, f"{name}.json")
        with open(token_path, "w", encoding='utf-8') as f:
            f.write(token)
        os.chmod(token_path, 0o600)
        with open(info_path, "w", encoding='utf-8') as f:
            json.dump(oauth, f, indent=2, ensure_ascii=False)
        # 重新写入 Keychain 加 -A 权限
        keychain_set(KS, KA, token)
        cur_path = os.path.join(ACCOUNTS_DIR, "current.token")
        with open(cur_path, "w", encoding='utf-8') as f:
            f.write(token)
        os.chmod(cur_path, 0o600)
        return True, oauth.get("emailAddress", name)
    except Exception as e:
        return False, str(e)

def short_title(name):
    """菜单栏标题：取账号名前4字符大写"""
    return name[:4].upper() if name else "??"


# ── Main App ──────────────────────────────────────────────────────────────────

class CCLoginApp(rumps.App):
    def __init__(self):
        super().__init__("CC", quit_button=None)
        self._rebuild()

    def _rebuild(self):
        cur_name  = current_account_name()
        cur_email = current_email()
        self.title = f"⚡{short_title(cur_name)}"
        self.menu.clear()

        # ── 当前状态 ──
        hdr = rumps.MenuItem(f"当前: {cur_email or '未登录'}")
        hdr.set_callback(None)
        self.menu.add(hdr)
        self.menu.add(rumps.separator)

        # ── 账号列表（动态） ──
        accounts = list_accounts()
        if accounts:
            for name in accounts:
                email = account_email(name)
                mark  = "✓  " if name == cur_name else "    "
                item  = rumps.MenuItem(
                    f"{mark}{name}   {email}",
                    callback=self._make_switch_cb(name)
                )
                self.menu.add(item)
        else:
            empty = rumps.MenuItem("（无已保存账号）")
            empty.set_callback(None)
            self.menu.add(empty)

        self.menu.add(rumps.separator)

        # ── 操作 ──
        self.menu.add(rumps.MenuItem("⇄  一键切换", callback=self.quick_switch))
        self.menu.add(rumps.MenuItem("＋  保存当前账号…", callback=self.save_current))

        self.menu.add(rumps.separator)

        # ── 凭证 ──
        cred_menu = rumps.MenuItem("🔑  账号凭证")
        for name in accounts:
            sub = rumps.MenuItem(name)
            sub.add(rumps.MenuItem("复制邮箱", callback=self._make_copy_email_cb(name)))
            sub.add(rumps.MenuItem("复制密码", callback=self._make_copy_pwd_cb(name)))
            cred_menu.add(sub)
        cred_menu.add(rumps.separator)
        cred_menu.add(rumps.MenuItem("绑定/修改密码…", callback=self.bind_credentials))
        self.menu.add(cred_menu)

        self.menu.add(rumps.separator)
        self.menu.add(rumps.MenuItem("↺  刷新", callback=self.refresh))
        self.menu.add(rumps.separator)
        self.menu.add(rumps.MenuItem("退出", callback=self.quit_app))

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def _make_switch_cb(self, name):
        def cb(_):
            if name == current_account_name():
                rumps.notification("cc-login", "", f"已经是 {name}", sound=False)
                return
            ok, msg = do_switch(name)
            if ok:
                self._rebuild()
                rumps.notification("cc-login", "切换成功", f"已切换到 {name}  {msg}", sound=False)
            else:
                rumps.alert(f"切换失败: {msg}")
        return cb

    @rumps.clicked("⇄  一键切换")
    def quick_switch(self, _):
        cur   = current_account_name()
        accounts = list_accounts()
        others = [n for n in accounts if n != cur]
        if not others:
            rumps.alert("只有一个账号，无法切换")
            return
        target = others[0]
        ok, msg = do_switch(target)
        if ok:
            self._rebuild()
            rumps.notification("cc-login", "切换成功 ✓", f"已切换到 {target}  {msg}", sound=False)
        else:
            rumps.alert(f"切换失败: {msg}")

    @rumps.clicked("＋  保存当前账号…")
    def save_current(self, _):
        email = current_email()
        # 用邮箱 @ 前面的部分作为默认账号名
        default_name = email.split("@")[0].lower() if email else ""
        resp = rumps.Window(
            message=f"当前账号: {email}\n保存为（账号名）:",
            title="保存当前账号",
            default_text=default_name,
            ok="保存",
            cancel="取消",
            dimensions=(300, 40),
        ).run()
        if resp.clicked and resp.text.strip():
            name = resp.text.strip().lower()
            ok, msg = do_save(name)
            if ok:
                self._rebuild()
                rumps.notification("cc-login", "保存成功", f"{name}  {msg}", sound=False)
            else:
                rumps.alert(f"保存失败: {msg}")

    def _make_copy_email_cb(self, name):
        def cb(_):
            email = account_email(name)
            subprocess.run(["pbcopy"], input=email, text=True)
            rumps.notification("cc-login", "", f"已复制邮箱: {email}", sound=False)
        return cb

    def _make_copy_pwd_cb(self, name):
        def cb(_):
            pwd = keychain_get(CRED_SVC, name)
            if not pwd:
                rumps.notification("cc-login", "", f"{name} 尚未绑定密码", sound=False)
                return
            subprocess.run(["pbcopy"], input=pwd, text=True)
            rumps.notification("cc-login", "", f"已复制 {name} 密码", sound=False)
        return cb

    @rumps.clicked("绑定/修改密码…")
    def bind_credentials(self, _):
        for name in list_accounts():
            email    = account_email(name)
            existing = keychain_get(CRED_SVC, name)
            hint     = "当前已绑定，留空保持不变" if existing else "输入该账号的登录密码"
            resp = rumps.Window(
                message=hint,
                title=f"绑定密码 — {name}  {email}",
                default_text="",
                ok="保存",
                cancel="跳过",
                dimensions=(320, 40),
            ).run()
            if resp.clicked and resp.text.strip():
                keychain_set(CRED_SVC, name, resp.text.strip())
                rumps.notification("cc-login", "", f"{name} 密码已保存", sound=False)

    def refresh(self, _):
        self._rebuild()

    def quit_app(self, _):
        rumps.quit_application()


if __name__ == "__main__":
    CCLoginApp().run()
