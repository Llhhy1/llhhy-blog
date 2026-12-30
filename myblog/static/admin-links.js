/* 友链管理：上下移排序整单提交（v7.8.0 迁出；编辑行展开已收口到 admin-base.js） */
(function () {
    // 排序：按当前 DOM 顺序重算 ids 后整单提交，服务端 `reorder_friend_links_core` 按序号写 sort。
    // 顺序从 DOM 取而不是从页面初始值取，是为了让「连点两次 ↑」在一次提交后仍与看到的一致。
    var form = document.getElementById("link-reorder-form");
    var input = document.getElementById("link-reorder-ids");
    var body = document.getElementById("link-tbody");
    if (!form || !input || !body) return;
    function ordered_ids() {
      var out = [];
      body.querySelectorAll("tr[data-id]").forEach(function (tr) { out.push(tr.getAttribute("data-id")); });
      return out.join(",");
    }
    body.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-move]") : null;
      if (!btn) return;
      var row = btn.closest("tr");
      if (!row) return;
      var want_up = btn.getAttribute("data-move") === "up";
      var other = want_up ? row.previousElementSibling : row.nextElementSibling;
      // 只认友链行：编辑行（无 data-id）夹在中间时不该被当成邻居换掉
      while (other && !other.hasAttribute("data-id")) {
        other = want_up ? other.previousElementSibling : other.nextElementSibling;
      }
      if (!other) return;
      if (want_up) { body.insertBefore(row, other); } else { body.insertBefore(other, row); }
      input.value = ordered_ids();
      form.submit();
    });
  })();
