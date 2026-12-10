(function () {
  var button = document.querySelector("[aria-controls=menu]"), menu = document.getElementById("menu");
  if (!button || !menu) return;
  button.addEventListener("click", function () {
    var open = menu.classList.toggle("is-open");
    button.setAttribute("aria-expanded", open ? "true" : "false");
  });
})();
