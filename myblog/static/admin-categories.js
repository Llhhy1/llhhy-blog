/* 分类管理：删除前按是否选择转移目标给出不同确认（v7.8.0 迁出；编辑行展开已收口到 admin-base.js） */
(function () {
    document.querySelectorAll(".merge-form").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        var sel = f.querySelector('select[name="move_to"]');
        var target = sel && sel.value ? sel.options[sel.selectedIndex].text : "";
        var msg = target
          ? '删除该分类，并把其下文章转移到「' + target + '」？'
          : '直接删除该分类？其下文章会变成「无分类」。';
        if (!confirm(msg)) e.preventDefault();
      });
    });
  })();
