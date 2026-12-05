"""表单语义与焦点可见性守卫（v6.1.0）。

背景：v6.0.0 补齐了「可访问名（label/aria-label）+ 状态播报（aria-live）+ 验证码键盘可达」，
但三件同为 WCAG AA 级的事没做，且既有 `test_wcag_contrast.py` 只判对比度、`test_a11y_*`
只判标签存在，都不覆盖：

1. **SC 1.3.5 输入用途（AA）**：`autocomplete` 缺失。浏览器与密码管理器靠它识别字段用途，
   缺失则登录/注册不能自动填充；屏幕阅读器也无法按「用户名 / 当前密码 / 新密码」播报。
   两步验证框已有 `one-time-code`，是既有正确样例。
2. **`name` 属性缺失**：所有表单 `input` 只有 `id`。`id` 供 `label[for]` 与 `aria-label` 用，
   但自动填充与密码管理器认的是 `name`（部分浏览器回退到 `id` 的 name 语义，不可依赖）。
   Vue 的 `v-model` 不需要 `name` 提交，所以这层一直没人补 —— 属于**语义基础设施缺口**，
   不是样式问题。
3. **SC 2.4.7 焦点可见（AA）**：后台 Markdown 编辑区 `.md-pane textarea` 是
   `border: none; outline: none` 且无任何替代焦点指示 —— 键盘用户进入编辑区后
   看不到光标落点。admin.css 其余 7 处 `outline: none` 均有
   `border-color: var(--accent) + box-shadow` 替代，只有这处没有。

**判据只落在"必须有"的字段上**：验证码框不要求 `autocomplete`（它不是用户身份字段，
浏览器不该填），所以下面按字段白名单断言，不做「所有 input 都要 autocomplete」的全量判定 ——
那样会逼着给验证码加 `autocomplete="off"` 之类的噪音。
"""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "vue-frontend" / "src"

# 参与「必须有 name」的组件（表单类）
FORM_COMPONENTS = [
    "views/LoginView.vue",
    "views/RegisterView.vue",
    "components/CommentForm.vue",
    "views/GuestbookView.vue",
    "components/Sidebar.vue",
]


def _read(rel):
    return (SRC / rel).read_text(encoding="utf-8")


def _input_tags(src):
    """取出所有 <input ...> 开标签（含多行属性），返回 (行号, 标签文本)。"""
    out = []
    for m in re.finditer(r"<input\b[^>]*>", src, re.S):
        out.append((src[: m.start()].count("\n") + 1, m.group(0)))
    return out


@pytest.mark.parametrize("rel", FORM_COMPONENTS)
def test_every_form_input_has_name(rel):
    """每个表单 input 必须有 name（自动填充 / 密码管理器的识别依据）。"""
    src = _read(rel)
    tags = _input_tags(src)
    assert tags, f"{rel}: 未找到 input，守卫失去锚点"
    missing = [(ln, t[:70]) for ln, t in tags if not re.search(r"\bname\s*=", t)]
    assert not missing, (
        f"{rel}: {len(missing)} 个 input 缺 name —— "
        + "; ".join(f"L{ln} {t}" for ln, t in missing)
    )


def test_login_autocomplete():
    """登录页：用户名 / 当前密码 / 动态码 三者的 autocomplete 必须正确。"""
    src = _read("views/LoginView.vue")
    by_id = {m.group(1): m.group(0) for m in re.finditer(r"<input\b[^>]*\bid=\"([^\"]+)\"[^>]*>", src, re.S)}
    assert {"login-user", "login-pass", "login-2fa"} <= set(by_id), (
        f"登录页 input id 变动，守卫失去锚点：{sorted(by_id)}"
    )
    assert 'autocomplete="username"' in by_id["login-user"], "用户名应 autocomplete=username"
    assert 'autocomplete="current-password"' in by_id["login-pass"], "登录密码应 current-password（不是 new-password）"
    assert 'autocomplete="one-time-code"' in by_id["login-2fa"], "动态码应 one-time-code"


def test_register_autocomplete():
    """注册页：新账号 / 邮箱 / 新密码（含确认框）的 autocomplete 必须正确。"""
    src = _read("views/RegisterView.vue")
    by_id = {m.group(1): m.group(0) for m in re.finditer(r"<input\b[^>]*\bid=\"([^\"]+)\"[^>]*>", src, re.S)}
    assert {"reg-user", "reg-email", "reg-pass", "reg-confirm"} <= set(by_id), (
        f"注册页 input id 变动，守卫失去锚点：{sorted(by_id)}"
    )
    assert 'autocomplete="username"' in by_id["reg-user"], "用户名应 autocomplete=username"
    assert 'autocomplete="email"' in by_id["reg-email"], "邮箱应 autocomplete=email"
    assert 'autocomplete="new-password"' in by_id["reg-pass"], "注册密码应 new-password"
    # 确认框同为 new-password：浏览器对两个 new-password 会当成「设置新密码」一次填两格
    assert 'autocomplete="new-password"' in by_id["reg-confirm"], "确认密码应 new-password"
    assert 'autocomplete="current-password"' not in by_id["reg-pass"], (
        "注册页用 current-password 会让密码管理器填旧密码"
    )


def test_admin_markdown_pane_has_focus_indicator():
    """后台 Markdown 编辑区：outline:none 必须有替代焦点指示（SC 2.4.7）。"""
    css = (ROOT / "myblog" / "static" / "admin.css").read_text(encoding="utf-8")
    m = re.search(r"\.md-pane textarea\s*\{([^}]*)\}", css)
    assert m, "未找到 .md-pane textarea 规则，守卫失去锚点"
    block = m.group(1)
    assert "outline: none" in block, (
        "本守卫针对「outline:none 无替代」的缺陷；若已改为保留默认 outline，"
        "请删除这条断言并说明"
    )
    # 替代指示可以是 focus 规则内的 box-shadow / inset 描边 / border-color
    focus_rules = re.findall(r"\.md-pane textarea[^{]*:focus-visible[^{]*\{([^}]*)\}", css)
    focus_rules += re.findall(r"\.md-pane textarea[^{]*:focus[^{]*\{([^}]*)\}", css)
    assert focus_rules, "缺少 .md-pane textarea:focus(-visible) 规则"
    joined = " ".join(focus_rules)
    assert ("box-shadow" in joined) or ("outline" in joined and "none" not in joined), (
        f"焦点规则需有可见指示（box-shadow 或非 none 的 outline），实际：{joined[:160]}"
    )
