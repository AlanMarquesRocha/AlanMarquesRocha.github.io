// Aplica o tema salvo (claro/escuro) antes de a página ser desenhada, evitando o "piscar".
// Fica em arquivo próprio para que a política de segurança (CSP) não precise liberar scripts embutidos.
try {
  document.documentElement.dataset.tema = localStorage.getItem("tema") || "";
  // zoom escolhido na barra lateral (80% a 150%); aplicado aqui para a página já abrir no tamanho certo
  var zoom = parseFloat(localStorage.getItem("zoom"));
  if (zoom >= 0.8 && zoom <= 1.5 && zoom !== 1) document.documentElement.style.zoom = String(zoom);
} catch (e) {
  /* navegador sem localStorage (ex.: modo restrito): fica o tema do sistema */
}
