// Leva dos endereços antigos ao atual, preservando a âncora (#...).
// O destino vem do atributo data-destino e só é aceito se for um caminho relativo do próprio site.
(function () {
  var s = document.currentScript;
  var destino = s && s.getAttribute("data-destino");
  if (!destino || /^[a-z][a-z0-9+.-]*:|^\/\/|\\/i.test(destino)) return; // sem esquema, sem "//", sem "\"
  location.replace(destino + location.hash);
})();
