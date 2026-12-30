/* 极简写作页：字数/本地草稿/粘贴拖拽上传/标签快捷（v7.8.0 从模板内联迁出） */
  (function () {
    var form = document.getElementById("qw-form");
    if (!form) return;
    var ta = document.getElementById("content");
    var titleEl = document.getElementById("qw-title");
    var countEl = document.getElementById("qw-count");
    var statusEl = document.getElementById("upload-status");
    var csrfEl = form.querySelector('input[name="csrf_token"]');
    var csrf = csrfEl ? csrfEl.value : "";
    var KEY = "draft:llhhy:quick";

    function updateCount() {
      var n = (ta.value || "").replace(/\s/g, "").length;
      if (countEl) countEl.textContent = n ? ("约 " + n + " 字") : "";
    }

    /* 本地草稿：新建页刷新/关掉不丢稿（与 edit_post 的 draft:llhhy:new 同思路） */
    var tTimer = null;
    function saveDraft() {
      try { localStorage.setItem(KEY, JSON.stringify({ title: titleEl.value, content: ta.value })); } catch (e) {}
    }
    function clearDraft() { try { localStorage.removeItem(KEY); } catch (e) {} }
    function scheduleSave() { if (tTimer) clearTimeout(tTimer); tTimer = setTimeout(saveDraft, 1200); }
    (function restoreDraft() {
      var raw = null;
      try { raw = localStorage.getItem(KEY); } catch (e) {}
      if (!raw || (ta.value || "").trim()) return;
      try {
        var d = JSON.parse(raw);
        if (d && d.content) {
          ta.value = d.content;
          if (titleEl) titleEl.value = d.title || "";
          updateCount();
        }
      } catch (e) {}
    })();
    ta.addEventListener("input", function () { updateCount(); scheduleSave(); });
    if (titleEl) titleEl.addEventListener("input", scheduleSave);
    form.addEventListener("submit", clearDraft);

    /* ⌘/Ctrl + Enter 直接发布 */
    ta.addEventListener("keydown", function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
        ev.preventDefault();
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
      }
    });

    /* 图片上传（粘贴 / 拖入 / 按钮由 script.js 的 bindUpload 处理） */
    function insertAtCursor(tag) {
      var s = ta.selectionStart, e = ta.selectionEnd, v = ta.value;
      ta.value = v.slice(0, s) + tag + v.slice(e);
      var pos = s + tag.length;
      ta.focus();
      ta.setSelectionRange(pos, pos);
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    }
    function uploadFile(file) {
      if (!file) return;
      var fd = new FormData();
      fd.append("file", file);
      if (csrf) fd.append("csrf_token", csrf);
      if (statusEl) statusEl.textContent = "上传中…";
      fetch("/admin/upload", { method: "POST", body: fd, credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d || d.error) {
            if (statusEl) statusEl.textContent = "⚠️ " + ((d && d.error) || "上传失败");
            return;
          }
          var name = String(file.name || "图片").replace(/[\[\]]/g, "");
          insertAtCursor("\n![" + name + "](" + d.url + ")\n");
          if (statusEl) statusEl.textContent = "已插入 ✓";
        })
        .catch(function () { if (statusEl) statusEl.textContent = "上传失败，请重试"; });
    }
    ta.addEventListener("paste", function (ev) {
      var items = (ev.clipboardData && ev.clipboardData.items) || [];
      for (var i = 0; i < items.length; i++) {
        if (items[i].type && items[i].type.indexOf("image") === 0) {
          var f = items[i].getAsFile();
          if (f) { ev.preventDefault(); uploadFile(f); }
          break;
        }
      }
    });
    ta.addEventListener("dragover", function (ev) { ev.preventDefault(); });
    ta.addEventListener("drop", function (ev) {
      var files = (ev.dataTransfer && ev.dataTransfer.files) || [];
      for (var i = 0; i < files.length; i++) {
        if (files[i].type && files[i].type.indexOf("image/") === 0) {
          ev.preventDefault();
          uploadFile(files[i]);
          break;
        }
      }
    });

    /* 标签建议：现有标签点一下加入/取消 */
    var tagsEl = document.getElementById("q-tags");
    document.querySelectorAll(".qw-tag").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (!tagsEl) return;
        var t = btn.getAttribute("data-tag") || "";
        var cur = tagsEl.value.split(/[，,]/).map(function (s) { return s.trim(); }).filter(Boolean);
        var at = cur.indexOf(t);
        if (at >= 0) cur.splice(at, 1); else cur.push(t);
        tagsEl.value = cur.join(", ");
      });
    });

    updateCount();
  })();
