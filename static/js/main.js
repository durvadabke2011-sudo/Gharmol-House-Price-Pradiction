/* ============================================================
   GharMol – Indian House Price Predictor
   Main JavaScript Utilities
   ============================================================ */

"use strict";

/* ── INR Formatter ── */
function formatINR(amount) {
  amount = Math.round(parseFloat(amount));
  if (isNaN(amount)) return '0';
  var s     = Math.abs(amount).toString();
  var sign  = amount < 0 ? '-' : '';
  if (s.length <= 3) return sign + s;
  var last3 = s.slice(-3);
  var rest  = s.slice(0, -3);
  var parts = [];
  while (rest.length > 2) { parts.push(rest.slice(-2)); rest = rest.slice(0,-2); }
  if (rest) parts.push(rest);
  parts.reverse();
  return sign + parts.join(',') + ',' + last3;
}

function inrLabel(amount) {
  var a = parseFloat(amount);
  if (a >= 1e7)  return 'Rs ' + formatINR(a) + ' (' + (a/1e7).toFixed(2) + ' Cr)';
  if (a >= 1e5)  return 'Rs ' + formatINR(a) + ' (' + (a/1e5).toFixed(2) + ' L)';
  return 'Rs ' + formatINR(a);
}

/* ── Live price preview on any input[data-price-preview] ── */
document.addEventListener('DOMContentLoaded', function () {

  /* Price preview inputs */
  document.querySelectorAll('[data-price-preview]').forEach(function (input) {
    var targetId = input.getAttribute('data-price-preview');
    var target   = document.getElementById(targetId);
    if (!target) return;
    input.addEventListener('input', function () {
      var v = parseFloat(this.value);
      if (!v || v <= 0) { target.textContent = ''; return; }
      target.textContent = inrLabel(v);
    });
  });

  /* Auto-dismiss flash alerts after 5 seconds */
  document.querySelectorAll('.alert.alert-dismissible').forEach(function (el) {
    setTimeout(function () {
      var btn = el.querySelector('.btn-close');
      if (btn) btn.click();
    }, 5000);
  });

  /* Confirm delete buttons */
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      if (!confirm(this.getAttribute('data-confirm'))) {
        e.preventDefault();
      }
    });
  });

  /* Upload zone drag & drop */
  var zone  = document.getElementById('uploadZone');
  var input = document.getElementById('fileInput');
  if (zone && input) {
    zone.addEventListener('click', function () { input.click(); });

    function setFile(name) {
      var disp    = document.getElementById('fileNameDisplay');
      var dispTxt = document.getElementById('fileNameText');
      var btn     = document.getElementById('uploadBtn');
      var btnTxt  = document.getElementById('uploadBtnText');
      if (disp)    disp.style.display = 'block';
      if (dispTxt) dispTxt.textContent = name;
      if (btn)     btn.disabled = false;
      if (btnTxt)  btnTxt.textContent = 'Upload "' + name + '"';
    }

    input.addEventListener('change', function () {
      if (this.files.length) setFile(this.files[0].name);
    });
    zone.addEventListener('dragover', function (e) {
      e.preventDefault(); zone.classList.add('dragover');
    });
    zone.addEventListener('dragleave', function () {
      zone.classList.remove('dragover');
    });
    zone.addEventListener('drop', function (e) {
      e.preventDefault();
      zone.classList.remove('dragover');
      if (e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        setFile(e.dataTransfer.files[0].name);
      }
    });
    var uploadForm = document.getElementById('uploadForm');
    if (uploadForm) {
      uploadForm.addEventListener('submit', function () {
        var btn    = document.getElementById('uploadBtn');
        var btnTxt = document.getElementById('uploadBtnText');
        if (btn)    btn.disabled = true;
        if (btnTxt) btnTxt.textContent = 'Uploading…';
      });
    }
  }

  /* EMI Calculator */
  var emiForm = document.getElementById('emiForm');
  if (emiForm) {
    emiForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var P = parseFloat(document.getElementById('loanAmount').value);
      var r = parseFloat(document.getElementById('interestRate').value) / 12 / 100;
      var n = parseFloat(document.getElementById('tenure').value) * 12;
      if (!P || !r || !n) return;
      var emi   = P * r * Math.pow(1+r,n) / (Math.pow(1+r,n) - 1);
      var total = emi * n;
      var interest = total - P;
      var res = document.getElementById('emiResult');
      if (res) {
        res.innerHTML =
          '<div class="row g-3 text-center">' +
          '<div class="col-md-4"><div class="fw-700 text-muted small">Monthly EMI</div>' +
          '<div class="fw-800 fs-4" style="color:#FF671F">Rs ' + formatINR(emi) + '</div></div>' +
          '<div class="col-md-4"><div class="fw-700 text-muted small">Total Interest</div>' +
          '<div class="fw-800 fs-5" style="color:#046A38">Rs ' + formatINR(interest) + '</div></div>' +
          '<div class="col-md-4"><div class="fw-700 text-muted small">Total Payable</div>' +
          '<div class="fw-800 fs-5" style="color:#0A1931">Rs ' + formatINR(total) + '</div></div>' +
          '</div>';
        res.style.display = 'block';
      }
    });
  }

});

/* ── Expose helpers globally ── */
window.GharMol = { formatINR: formatINR, inrLabel: inrLabel };
