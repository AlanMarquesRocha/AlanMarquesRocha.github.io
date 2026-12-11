// Comportamentos do site: menu móvel, tema, índice da página e filtro de publicações.
(function () {
  "use strict";

  // menu em telas pequenas
  const menuBtn = document.querySelector(".menu-btn");
  const nav = document.getElementById("nav");
  if (menuBtn && nav) {
    menuBtn.addEventListener("click", () => {
      const aberto = nav.classList.toggle("aberto");
      menuBtn.setAttribute("aria-expanded", String(aberto));
    });
  }

  // tema claro/escuro (lembra a escolha)
  const temaBtn = document.querySelector(".tema-btn");
  if (temaBtn) {
    temaBtn.addEventListener("click", () => {
      const raiz = document.documentElement;
      const escuroAgora = raiz.dataset.tema
        ? raiz.dataset.tema === "escuro"
        : matchMedia("(prefers-color-scheme: dark)").matches;
      raiz.dataset.tema = escuroAgora ? "claro" : "escuro";
      localStorage.setItem("tema", raiz.dataset.tema);
    });
  }

  // trocar de idioma mantém a seção da página (âncora)
  document.querySelectorAll("a.bandeira").forEach((a) => {
    a.addEventListener("click", () => {
      if (location.hash) a.href = a.href.split("#")[0] + location.hash;
    });
  });

  // botão "voltar ao topo"
  const topo = document.querySelector(".topo-btn");
  if (topo) {
    topo.hidden = false;
    const atualizar = () => topo.classList.toggle("visivel", window.scrollY > 400);
    window.addEventListener("scroll", atualizar, { passive: true });
    atualizar();
    topo.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      document.querySelector(".marca")?.focus({ preventScroll: true });
    });
  }

  // índice lateral: destaca a seção visível
  const links = document.querySelectorAll(".indice a");
  if (links.length && "IntersectionObserver" in window) {
    const porId = new Map([...links].map((a) => [a.hash.slice(1), a]));
    const obs = new IntersectionObserver((entradas) => {
      entradas.forEach((e) => {
        if (e.isIntersecting) {
          links.forEach((a) => a.classList.remove("ativo"));
          const a = porId.get(e.target.id);
          if (a) a.classList.add("ativo");
        }
      });
    }, { rootMargin: "-90px 0px -60% 0px" });
    porId.forEach((_, id) => { const s = document.getElementById(id); if (s) obs.observe(s); });
  }

  // publicações: busca + filtro por tipo
  const filtros = document.querySelector("[data-filtros]");
  if (filtros) {
    const busca = filtros.querySelector("[data-busca]");
    const chips = filtros.querySelectorAll(".chip");
    const pubs = document.querySelectorAll(".pub");
    const anos = document.querySelectorAll("[data-ano]");
    const semResultado = document.querySelector("[data-sem-resultado]");
    let tipo = "";
    const normalizar = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

    const aplicar = () => {
      const termos = normalizar(busca.value).split(/\s+/).filter(Boolean);
      let visiveis = 0;
      pubs.forEach((p) => {
        const texto = normalizar(p.dataset.busca);
        const ok = (!tipo || p.dataset.tipo === tipo) && termos.every((t) => texto.includes(t));
        p.hidden = !ok;
        if (ok) visiveis++;
      });
      anos.forEach((s) => { s.hidden = !s.querySelector(".pub:not([hidden])"); });
      semResultado.hidden = visiveis > 0;
    };
    busca.addEventListener("input", aplicar);
    chips.forEach((c) => c.addEventListener("click", () => {
      chips.forEach((x) => x.setAttribute("aria-pressed", "false"));
      c.setAttribute("aria-pressed", "true");
      tipo = c.dataset.tipo;
      aplicar();
    }));
  }
})();
