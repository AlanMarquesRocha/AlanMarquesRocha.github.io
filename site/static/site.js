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

  // fundo do topo e da seção de contato: rede de conexões em movimento
  // (partículas que se ligam quando se aproximam); cada tela anima só enquanto está visível
  document.querySelectorAll(".heroi-rede").forEach((tela) => {
    if (!tela.getContext) return;
    const ctx = tela.getContext("2d");
    const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const DIST = 150;
    let nos = [], w = 0, h = 0, visivel = true;

    const montar = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = tela.clientWidth; h = tela.clientHeight;
      tela.width = w * dpr; tela.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.max(35, Math.min(110, Math.round((w * h) / 9500)));
      nos = Array.from({ length: n }, () => ({
        x: Math.random() * w, y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.55, vy: (Math.random() - 0.5) * 0.55,
        r: 1.6 + Math.random() * 1.8, ouro: Math.random() < 0.12,
      }));
    };

    // um pouco mais suave atrás do texto (à esquerda), sem sumir
    const alfa = (x) => 0.55 + 0.45 * Math.min(1, Math.max(0, x / w));

    const passo = () => {
      nos.forEach((p) => {
        p.x += p.vx; p.y += p.vy;
        if (p.x < -20) p.x = w + 20; else if (p.x > w + 20) p.x = -20;
        if (p.y < -20) p.y = h + 20; else if (p.y > h + 20) p.y = -20;
      });
    };

    const desenhar = () => {
      ctx.clearRect(0, 0, w, h);
      ctx.lineWidth = 1;
      for (let i = 0; i < nos.length; i++) {
        const a = nos[i];
        for (let k = i + 1; k < nos.length; k++) {
          const b = nos[k];
          const dx = a.x - b.x, dy = a.y - b.y;
          const d2 = dx * dx + dy * dy;
          if (d2 < DIST * DIST) {
            const f = 1 - Math.sqrt(d2) / DIST;
            ctx.strokeStyle = `rgba(170,205,245,${0.42 * f * alfa((a.x + b.x) / 2)})`;
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
          }
        }
      }
      nos.forEach((p) => {
        ctx.fillStyle = p.ouro ? `rgba(229,180,46,${0.9 * alfa(p.x)})` : `rgba(215,230,250,${0.75 * alfa(p.x)})`;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.283); ctx.fill();
      });
    };

    const laco = () => {
      if (visivel && !document.hidden) { passo(); desenhar(); }
      requestAnimationFrame(laco);
    };
    montar();
    if (parado) desenhar(); else requestAnimationFrame(laco);
    let r;
    window.addEventListener("resize", () => { clearTimeout(r); r = setTimeout(() => { montar(); desenhar(); }, 150); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((es) => { visivel = es[0].isIntersecting; }).observe(tela);
    }
  });

  // formulário de contato: envio em segundo plano, sem sair da página
  const form = document.querySelector("[data-contato]");
  if (form) {
    const status = form.querySelector(".contato-status");
    const botao = form.querySelector("[data-enviar]");
    const mostrar = (chave, classe) => { status.textContent = status.dataset[chave]; status.className = "contato-status " + (classe || ""); };
    // regras: nome sem dígitos (letras, espaços, hífen, apóstrofo e ponto; ao menos 2 letras);
    // e-mail no formato nome@dominio.ext; assunto e mensagem não podem ficar em branco
    const REGRAS = {
      nome: (v) => /^[\p{L}][\p{L}\p{M} .'’-]*$/u.test(v) && (v.match(/\p{L}/gu) || []).length >= 2,
      email: (v) => /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(v),
      texto: (v) => v.length > 0,
    };
    const conferir = (campo) => {
      const v = campo.value.trim();
      const ok = REGRAS[campo.dataset.regra](v);
      const erro = document.getElementById(campo.getAttribute("aria-describedby"));
      campo.setAttribute("aria-invalid", String(!ok));
      if (erro) erro.textContent = ok ? "" : erro.dataset.msg;
      return ok;
    };
    const campos = form.querySelectorAll("[data-regra]");
    campos.forEach((c) => {
      c.addEventListener("blur", () => { if (c.value.trim()) conferir(c); });
      c.addEventListener("input", () => { if (c.getAttribute("aria-invalid") === "true") conferir(c); });
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      let valido = true;
      campos.forEach((c) => { if (!conferir(c)) valido = false; });
      if (!valido) { mostrar("invalido", "erro"); form.querySelector('[aria-invalid="true"]').focus(); return; }
      if (form.botcheck.checked) return;  // robôs marcam o campo escondido
      botao.disabled = true; mostrar("enviando");
      try {
        const r = await fetch(form.action, {
          method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(Object.fromEntries(new FormData(form))),
        });
        const dados = await r.json().catch(() => ({}));
        if (r.ok && dados.success !== false) { form.reset(); campos.forEach((c) => c.removeAttribute("aria-invalid")); mostrar("ok", "ok"); }
        else mostrar("erro", "erro");
      } catch (_) { mostrar("erro", "erro"); }
      botao.disabled = false;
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
