// Aplica o tema salvo (claro/escuro) antes de a página ser desenhada, evitando o "piscar".
// Fica em arquivo próprio para que a política de segurança (CSP) não precise liberar scripts embutidos.
try {
  document.documentElement.dataset.tema = localStorage.getItem("tema") || "";
} catch (e) {
  /* navegador sem localStorage (ex.: modo restrito): fica o tema do sistema */
}
