// 공통 UI 헬퍼
document.addEventListener("DOMContentLoaded", function () {
  // 카테고리 칩 선택 스타일 (체크박스 다중선택 — 각 칩은 자신의 체크 상태만 반영한다)
  document.querySelectorAll(".category-chip").forEach(function (chip) {
    var input = chip.querySelector("input");
    if (!input) return;
    input.addEventListener("change", function () {
      chip.classList.toggle("active", input.checked);
    });
  });
});
