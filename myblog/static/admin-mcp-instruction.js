/* 只读诊断说明页：复制按钮（v7.8.0 从模板内联迁出） */
    function _copyText(txt, btn) {
      function done() { var t = btn.textContent; btn.textContent = '✅ 已复制'; setTimeout(function(){ btn.textContent = t; }, 1500); }
      window.__copyText(txt).then(function (ok) { if (ok) done(); });
    }
    document.getElementById('copy-all').addEventListener('click', function(){
      _copyText(document.getElementById('instr-text').textContent, this);
    });
    document.getElementById('copy-json').addEventListener('click', function(){
      _copyText(document.getElementById('instr-json').textContent, this);
    });
