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

  // carrossel de publicações: setas, teclado e contador "1 de N"
  document.querySelectorAll("[data-carrossel]").forEach((c) => {
    const trilho = c.querySelector(".carrossel-trilho");
    const slides = c.querySelectorAll(".slide");
    const ant = c.querySelector("[data-anterior]");
    const prox = c.querySelector("[data-proximo]");
    const contador = c.querySelector(".carrossel-contador");
    const modelo = c.dataset.contador || "{i} / {n}";
    const atual = () => Math.round(trilho.scrollLeft / Math.max(trilho.clientWidth, 1));
    const ir = (i) => {
      i = Math.max(0, Math.min(slides.length - 1, i));
      trilho.scrollTo({ left: i * trilho.clientWidth });
    };
    const atualizar = () => {
      const i = atual();
      contador.textContent = modelo.replace("{i}", i + 1).replace("{n}", slides.length);
      ant.disabled = i <= 0;
      prox.disabled = i >= slides.length - 1;
      slides.forEach((s, k) => s.setAttribute("aria-hidden", String(k !== i)));
    };
    ant.addEventListener("click", () => ir(atual() - 1));
    prox.addEventListener("click", () => ir(atual() + 1));
    trilho.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); ir(atual() + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); ir(atual() - 1); }
    });
    let t;
    trilho.addEventListener("scroll", () => { clearTimeout(t); t = setTimeout(atualizar, 60); }, { passive: true });
    window.addEventListener("resize", () => ir(atual()));
    atualizar();
  });

  // fundo do topo: rede neural discreta (camadas de nós, conexões e pulsos)
  const tela = document.querySelector(".heroi-rede");
  if (tela && tela.getContext) {
    const ctx = tela.getContext("2d");
    const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let L = [], arestas = [], pulsos = [], w = 0, h = 0, visivel = true, quadro;

    const montar = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = tela.clientWidth; h = tela.clientHeight;
      tela.width = w * dpr; tela.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const camadas = w < 700 ? 4 : 7;
      L = [];
      for (let c = 0; c < camadas; c++) {
        const n = 3 + Math.floor(Math.random() * 4);
        const x = w * (0.08 + 0.9 * (c / (camadas - 1)));
        const col = [];
        for (let k = 0; k < n; k++) {
          col.push({ x, y: h * ((k + 1) / (n + 1)) + (Math.random() - 0.5) * 30, f: Math.random() * 6.28 });
        }
        L.push(col);
      }
      arestas = [];
      for (let c = 0; c < L.length - 1; c++) {
        L[c].forEach((a) => {
          L[c + 1].forEach((b) => { if (Math.random() < 0.55) arestas.push([a, b]); });
        });
      }
      pulsos = [];
    };

    // mais apagado à esquerda (atrás do texto), mais visível à direita
    const alfa = (x) => 0.25 + 0.75 * Math.min(1, Math.max(0, x / w));

    const desenhar = (tempo) => {
      ctx.clearRect(0, 0, w, h);
      const os = parado ? 0 : tempo / 2600;
      const pos = (n) => ({ x: n.x + Math.sin(os + n.f) * 4, y: n.y + Math.cos(os * 0.8 + n.f) * 5 });
      ctx.lineWidth = 1;
      arestas.forEach(([a, b]) => {
        const p = pos(a), q = pos(b);
        ctx.strokeStyle = `rgba(150,185,230,${0.09 * alfa(p.x)})`;
        ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke();
      });
      L.flat().forEach((n) => {
        const p = pos(n);
        ctx.fillStyle = `rgba(190,210,240,${0.38 * alfa(p.x)})`;
        ctx.beginPath(); ctx.arc(p.x, p.y, 2.3, 0, 6.283); ctx.fill();
      });
      if (!parado) {
        if (pulsos.length < 9 && Math.random() < 0.04 && arestas.length) {
          pulsos.push({ e: arestas[Math.floor(Math.random() * arestas.length)], t: 0, v: 0.004 + Math.random() * 0.004 });
        }
        pulsos = pulsos.filter((p) => p.t <= 1);
        pulsos.forEach((p) => {
          p.t += p.v;
          const a = pos(p.e[0]), b = pos(p.e[1]);
          const x = a.x + (b.x - a.x) * p.t, y = a.y + (b.y - a.y) * p.t;
          const g = ctx.createRadialGradient(x, y, 0, x, y, 7);
          g.addColorStop(0, `rgba(229,180,46,${0.55 * alfa(x)})`);
          g.addColorStop(1, "rgba(229,180,46,0)");
          ctx.fillStyle = g;
          ctx.beginPath(); ctx.arc(x, y, 7, 0, 6.283); ctx.fill();
        });
      }
    };

    const laco = (tempo) => {
      if (visivel && !document.hidden) desenhar(tempo);
      quadro = requestAnimationFrame(laco);
    };
    montar();
    if (parado) desenhar(0);
    else quadro = requestAnimationFrame(laco);
    let r;
    window.addEventListener("resize", () => { clearTimeout(r); r = setTimeout(() => { montar(); if (parado) desenhar(0); }, 150); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((es) => { visivel = es[0].isIntersecting; }).observe(tela);
    }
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
