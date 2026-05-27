# cc-login

**一键切换多个 Claude Pro 账号的 macOS / Windows 工具。**  
当一个 Claude Pro 账号用量到限时，点一下立刻换到另一个账号继续工作。

![macOS](https://img.shields.io/badge/macOS-12%2B-blue)
![Windows](https://img.shields.io/badge/Windows-10%2B-blue)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 为什么需要这个

Claude Pro 每个账号有每日/每月用量上限，到限后会提示"已达到用量限制"。

官方唯一的切换方式是：

```
claude logout → 打开浏览器 → 输入账号密码 → 等待登录完成
```

cc-login 的做法是提前保存好每个账号的登录凭证，切换时直接在本地替换，**整个过程不需要打开浏览器，不需要重新输入密码，1 秒完成。**

---

## 下载

> 前往 [Releases](../../releases/latest) 页面下载对应平台的安装包。

| 平台 | 文件 | 说明 |
|------|------|------|
| macOS | `cc-login-mac.zip` | 解压后拖入 Applications 文件夹 |
| Windows | `cc-login.exe` | 直接双击运行 |

---

## 工作原理

Claude Code 把登录凭证分两处存放：

- **Auth Token** — macOS Keychain（`Claude Safe Storage`）/ Windows Credential Manager
- **账号信息** — `~/.claude.json` 中的 `oauthAccount` 字段

cc-login 在你第一次保存账号时把这两者都快照下来，切换时一并替换，Claude Code 下次启动就认为是对应账号登录的状态。

账号密码单独存在系统 Keychain 中，**从不写入磁盘明文文件**。

---

## 使用方法

### 第一步：首次保存账号

确保已用 `claude login` 登录了第一个账号，然后：

- **macOS**：点击菜单栏 `⚡` 图标 → **＋ 保存当前账号…** → 输入名字（如 `alice`）
- **Windows**：右键托盘图标 → **＋ 保存当前账号…** → 输入名字

### 第二步：保存第二个账号

在终端执行：

```bash
claude logout && claude login
```

用浏览器登录第二个账号后，重复上面的保存步骤（名字填 `bob`）。

### 第三步：日常切换

| 操作 | macOS | Windows |
|------|-------|---------|
| 一键切换到另一个账号 | 点 **⇄ 一键切换** | 右键托盘 → **⇄ 一键切换** |
| 切换到指定账号 | 点菜单里的账号名 | 右键托盘 → 点账号名 |
| 复制账号密码 | **🔑 账号凭证** → 账号 → 复制密码 | 同左 |
| 查看当前账号 | 菜单栏顶部 | 托盘图标悬停 |

切换后重启 Claude Code 终端会话即生效，无需重新登录。

---

## 从源码运行 / 打包

### macOS

```bash
git clone https://github.com/yourname/cc-login.git
cd cc-login

pip install rumps py2app
python setup.py py2app --no-strip

cp -R dist/cc-login.app /Applications/
open /Applications/cc-login.app
```

### Windows

```bash
git clone https://github.com/yourname/cc-login.git
cd cc-login

pip install pystray Pillow keyring pyinstaller
pyinstaller --onefile --windowed --name cc-login cc-login-win.py

# 生成的 .exe 在 dist/ 目录
dist\cc-login.exe
```

---

## 开机自启

- **macOS**：系统设置 → 通用 → 登录项 → 添加 `cc-login.app`
- **Windows**：把 `cc-login.exe` 的快捷方式放入 `shell:startup` 文件夹

---

## SSH 会话说明（macOS）

通过 SSH 连接到本机（如用 Termius）时，SSH 会话默认无法访问 macOS Keychain，导致 Claude Code 要求重新登录。在 `~/.zshrc` 加入以下片段可自动修复：

```zsh
if [[ -n "$SSH_CONNECTION" ]]; then
    _f="$HOME/.claude/accounts/current.token"
    _ks="Claude Safe Storage"; _ka="Claude Key"
    if [[ -f "$_f" ]] && ! security find-generic-password -s "$_ks" -a "$_ka" -w &>/dev/null; then
        security delete-generic-password -s "$_ks" -a "$_ka" 2>/dev/null
        security add-generic-password -A -s "$_ks" -a "$_ka" -w "$(cat $_f)" 2>/dev/null
    fi
    unset _f _ks _ka
fi
```

---

## 文件结构

```
~/.claude/accounts/
├── alice.token       # OAuth token（chmod 600）
├── alice.json        # 账号元数据
├── bob.token
├── bob.json
└── current.token     # 当前激活账号的 token（SSH 恢复用）
```

---

## License

MIT
