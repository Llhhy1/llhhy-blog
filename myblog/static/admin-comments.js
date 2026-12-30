/* 评论管理：表头全选联动（v7.8.0 从模板内联迁出） */
  (function () {
    var head = document.getElementById('select-all-head');
    var all = document.getElementById('select-all');
    var rows = document.querySelectorAll('.row-check');
    function setAll(checked) { rows.forEach(function (r) { r.checked = checked; }); }
    if (head) head.addEventListener('change', function () { setAll(head.checked); });
    if (all) all.addEventListener('change', function () { setAll(all.checked); });
  })();
