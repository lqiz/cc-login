"""cc-login Windows — Claude Code account switcher (system tray)"""

import json
import os
import sys
import subprocess
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox

import keyring
import pystray
from PIL import Image, ImageDraw, ImageFont

ACCOUNTS_DIR = os.path.join(os.path.expanduser("~"), ".claude", "accounts")
CLAUDE_JSON  = os.path.join(os.path.expanduser("~"), ".claude.json")
KS           = "Claude Safe Storage"
KA           = "Claude Key"
CRED_SVC     = "cc-login-credentials"

os.makedirs(ACCOUNTS_DIR, exist_ok=True)


# ── Credential helpers ────────────────────────────────────────────────────────

def cred_get(service, account):
    try:
        return keyring.get_password(service, account) or ""
    except Exception:
        return ""

def cred_set(service, account, password):
    try:
        keyring.set_password(service, account, password)
    except Exception as e:
        messagebox.showerror("cc-login", f"保存凭证失败: {e}")


# ── Account helpers ───────────────────────────────────────────────────────────

def current_email():
    try:
        with open(CLAUDE_JSON, encoding="utf-8") as f:
            return json.load(f).get("oauthAccount", {}).get("emailAddress", "")
    except Exception:
        return ""

def list_accounts():
    names = []
    try:
        for fn in sorted(os.listdir(ACCOUNTS_DIR)):
            if fn.endswith(".json") and fn != "current.json":
                name = fn[:-5]
                if os.path.exists(os.path.join(ACCOUNTS_DIR, f"{name}.token")):
                    names.append(name)
    except Exception:
        pass
    return names

def account_email(name):
    path = os.path.join(ACCOUNTS_DIR, f"{name}.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("emailAddress", "")
    except Exception:
        return ""

def current_account_name():
    cur = current_email()
    for name in list_accounts():
        if account_email(name) == cur:
            return name
    return ""

def do_switch(name):
    token_path = os.path.join(ACCOUNTS_DIR, f"{name}.token")
    info_path  = os.path.join(ACCOUNTS_DIR, f"{name}.json")
    try:
        with open(token_path, encoding="utf-8") as f:
            token = f.read().strip()
        with open(info_path, encoding="utf-8") as f:
            oauth = json.load(f)
        cred_set(KS, KA, token)
        cur_path = os.path.join(ACCOUNTS_DIR, "current.token")
        with open(cur_path, "w", encoding="utf-8") as f:
            f.write(token)
        with open(CLAUDE_JSON, encoding="utf-8") as f:
            d = json.load(f)
        d["oauthAccount"] = oauth
        with open(CLAUDE_JSON, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
        return True, oauth.get("emailAddress", name)
    except Exception as e:
        return False, str(e)

def do_save(name):
    token = cred_get(KS, KA)
    if not token:
        return False, "未找到登录 token，请先 claude login"
    try:
        with open(CLAUDE_JSON, encoding="utf-8") as f:
            d = json.load(f)
        oauth = d.get("oauthAccount", {})
        token_path = os.path.join(ACCOUNTS_DIR, f"{name}.token")
        info_path  = os.path.join(ACCOUNTS_DIR, f"{name}.json")
        with open(token_path, "w", encoding="utf-8") as f:
            f.write(token)
        with open(info_path, "w", encoding="utf-8") as f:
            json.dump(oauth, f, indent=2, ensure_ascii=False)
        cred_set(KS, KA, token)
        cur_path = os.path.join(ACCOUNTS_DIR, "current.token")
        with open(cur_path, "w", encoding="utf-8") as f:
            f.write(token)
        return True, oauth.get("emailAddress", name)
    except Exception as e:
        return False, str(e)


# ── Tray icon ─────────────────────────────────────────────────────────────────

def make_icon(label="CC"):
    img  = Image.new("RGBA", (64, 64), (30, 30, 30, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, 60, 60], fill=(80, 140, 255, 255))
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except Exception:
        font = ImageFont.load_default()
    text = label[:2].upper()
    bbox = draw.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((64 - w) / 2, (64 - h) / 2 - 2), text, fill="white", font=font)
    return img


# ── Tray menu builder ─────────────────────────────────────────────────────────

def build_menu(tray):
    accounts = list_accounts()
    cur_name  = current_account_name()
    cur_email = current_email()

    items = [
        pystray.MenuItem(f"当前: {cur_email or '未登录'}", None, enabled=False),
        pystray.Menu.SEPARATOR,
    ]

    for name in accounts:
        email   = account_email(name)
        checked = name == cur_name
        label   = f"{'✓ ' if checked else '  '}{name}  {email}"
        items.append(pystray.MenuItem(label, make_switch_action(tray, name)))

    if not accounts:
        items.append(pystray.MenuItem("（无已保存账号）", None, enabled=False))

    items += [
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("⇄ 一键切换", make_quick_switch(tray)),
        pystray.MenuItem("＋ 保存当前账号…", make_save_action(tray)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("🔑 账号凭证", pystray.Menu(
            *[pystray.MenuItem(
                name,
                pystray.Menu(
                    pystray.MenuItem("复制邮箱",   make_copy_email(name)),
                    pystray.MenuItem("复制密码",   make_copy_pwd(name)),
                )
              ) for name in accounts],
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("绑定/修改密码…", make_bind_credentials(tray)),
        )),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出", lambda: tray.stop()),
    ]

    return pystray.Menu(*items)

def refresh_tray(tray):
    cur_name = current_account_name()
    label    = cur_name[:4].upper() if cur_name else "CC"
    tray.icon  = make_icon(label)
    tray.menu  = build_menu(tray)
    tray.title = f"cc-login  [{cur_name or '未登录'}]"

def run_in_tk(fn):
    """在主线程运行需要 Tkinter 的对话框"""
    t = threading.Thread(target=fn, daemon=True)
    t.start()
    t.join()

def make_switch_action(tray, name):
    def action(_icon, _item):
        if name == current_account_name():
            messagebox.showinfo("cc-login", f"已经是 {name}")
            return
        ok, msg = do_switch(name)
        if ok:
            refresh_tray(tray)
            messagebox.showinfo("cc-login", f"已切换到 {name}\n{msg}\n\n重启 Claude Code 生效")
        else:
            messagebox.showerror("cc-login", f"切换失败: {msg}")
    return action

def make_quick_switch(tray):
    def action(_icon, _item):
        cur      = current_account_name()
        accounts = list_accounts()
        others   = [n for n in accounts if n != cur]
        if not others:
            messagebox.showinfo("cc-login", "只有一个账号，无法切换")
            return
        target = others[0]
        ok, msg = do_switch(target)
        if ok:
            refresh_tray(tray)
            messagebox.showinfo("cc-login", f"已切换到 {target}\n{msg}\n\n重启 Claude Code 生效")
        else:
            messagebox.showerror("cc-login", f"切换失败: {msg}")
    return action

def make_save_action(tray):
    def action(_icon, _item):
        email   = current_email()
        default = email.split("@")[0].lower() if email else ""
        root = tk.Tk(); root.withdraw()
        name = simpledialog.askstring(
            "保存当前账号",
            f"当前账号: {email}\n保存为（账号名）:",
            initialvalue=default,
            parent=root,
        )
        root.destroy()
        if name and name.strip():
            ok, msg = do_save(name.strip().lower())
            if ok:
                refresh_tray(tray)
                messagebox.showinfo("cc-login", f"已保存 {name}\n{msg}")
            else:
                messagebox.showerror("cc-login", f"保存失败: {msg}")
    return action

def make_copy_email(name):
    def action(_icon, _item):
        email = account_email(name)
        root = tk.Tk(); root.withdraw()
        root.clipboard_clear(); root.clipboard_append(email)
        root.update(); root.destroy()
        messagebox.showinfo("cc-login", f"已复制邮箱: {email}")
    return action

def make_copy_pwd(name):
    def action(_icon, _item):
        pwd = cred_get(CRED_SVC, name)
        if not pwd:
            messagebox.showinfo("cc-login", f"{name} 尚未绑定密码")
            return
        root = tk.Tk(); root.withdraw()
        root.clipboard_clear(); root.clipboard_append(pwd)
        root.update(); root.destroy()
        messagebox.showinfo("cc-login", f"已复制 {name} 密码")
    return action

def make_bind_credentials(tray):
    def action(_icon, _item):
        for name in list_accounts():
            email    = account_email(name)
            existing = cred_get(CRED_SVC, name)
            hint     = "当前已绑定，留空保持不变" if existing else "输入该账号的登录密码"
            root = tk.Tk(); root.withdraw()
            pwd = simpledialog.askstring(
                f"绑定密码 — {name}",
                f"{email}\n{hint}:",
                show="*",
                parent=root,
            )
            root.destroy()
            if pwd and pwd.strip():
                cred_set(CRED_SVC, name, pwd.strip())
                messagebox.showinfo("cc-login", f"{name} 密码已保存")
    return action


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cur_name = current_account_name()
    label    = cur_name[:4].upper() if cur_name else "CC"
    icon_img = make_icon(label)

    tray = pystray.Icon("cc-login", icon_img, title=f"cc-login [{cur_name or '未登录'}]")
    tray.menu = build_menu(tray)
    tray.run()
