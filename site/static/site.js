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

  // barra lateral de zoom: aumenta/reduz a página inteira (80% a 150%) e lembra a escolha
  const barraZoom = document.querySelector(".zoom-barra");
  if (barraZoom) {
    const NIVEIS = [0.8, 0.9, 1, 1.1, 1.25, 1.5];
    const raizZoom = document.documentElement;
    const valor = barraZoom.querySelector(".zoom-valor");
    const mais = barraZoom.querySelector(".zoom-mais");
    const menos = barraZoom.querySelector(".zoom-menos");
    let atual = parseFloat(raizZoom.style.zoom) || 1;
    const aplicarZoom = (z) => {
      atual = z;
      raizZoom.style.zoom = z === 1 ? "" : String(z);
      barraZoom.style.zoom = z === 1 ? "" : String(1 / z);   // a barra mantém sempre o mesmo tamanho
      valor.textContent = `${Math.round(z * 100)}%`;
      valor.setAttribute("aria-label", `${valor.textContent} – ${valor.dataset.rotulo}`);  // inclui o texto visível
      mais.disabled = z >= NIVEIS[NIVEIS.length - 1];
      menos.disabled = z <= NIVEIS[0];
      try { z === 1 ? localStorage.removeItem("zoom") : localStorage.setItem("zoom", String(z)); } catch (e) { /* sem armazenamento */ }
      window.dispatchEvent(new Event("resize"));   // o cubo e outros elementos se reajustam
    };
    const passo = (dir) => {
      const i = NIVEIS.findIndex((n) => n >= atual - 0.001);
      const prox = NIVEIS[Math.min(NIVEIS.length - 1, Math.max(0, (i < 0 ? 2 : i) + dir))];
      aplicarZoom(prox);
    };
    mais.addEventListener("click", () => passo(+1));
    menos.addEventListener("click", () => passo(-1));
    valor.addEventListener("click", () => aplicarZoom(1));
    barraZoom.hidden = false;
    aplicarZoom(NIVEIS.includes(atual) ? atual : 1);
  }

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
      slides.forEach((s, k) => { s.inert = k !== i; s.removeAttribute("aria-hidden"); });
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
      if (form.dataset.enviando === "1") return;  // evita envio duplicado
      form.dataset.enviando = "1";
      botao.disabled = true; mostrar("enviando");
      // só os campos esperados, sem espaços nas pontas
      const corpo = {};
      ["access_key", "from_name", "botcheck", "name", "email", "subject", "message"].forEach((k) => {
        const c = form.elements[k];
        if (c) corpo[k] = k === "botcheck" ? c.checked : String(c.value).trim();
      });
      const controle = new AbortController();
      const limite = setTimeout(() => controle.abort(), 15000);  // 15 s sem resposta = falha
      try {
        const r = await fetch(form.action, {
          method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(corpo), signal: controle.signal,
        });
        const dados = await r.json().catch(() => null);
        // sucesso só com confirmação explícita do serviço; qualquer outra resposta mantém o texto para nova tentativa
        if (r.ok && dados && dados.success === true) {
          form.reset(); campos.forEach((c) => c.removeAttribute("aria-invalid")); mostrar("ok", "ok");
        } else {
          mostrar("erro", "erro");
        }
      } catch (_) {
        mostrar("erro", "erro");  // falha de rede ou tempo esgotado
      } finally {
        clearTimeout(limite);
        botao.disabled = false;
        delete form.dataset.enviando;
      }
    });
  }

  // cubo mágico: começa embaralhado, gira as camadas até resolver, pausa e recomeça
  const cena = document.querySelector(".cubo-cena .cubo");
  if (cena && getComputedStyle(cena.parentElement).display !== "none") {
    const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const P = parseFloat(getComputedStyle(cena.parentElement).getPropertyValue("--peca")) || 62;
    const CORES = { x1: "#c62828", "x-1": "#f57c00", "y-1": "#f5f5f5", y1: "#fdd835", z1: "#2e7d32", "z-1": "#1565c0" };
    // faces de cada peça: [normal, transformação da face]
    const FACES = [
      [[0, 0, 1], `translateZ(${P / 2}px)`], [[0, 0, -1], `rotateY(180deg) translateZ(${P / 2}px)`],
      [[1, 0, 0], `rotateY(90deg) translateZ(${P / 2}px)`], [[-1, 0, 0], `rotateY(-90deg) translateZ(${P / 2}px)`],
      [[0, -1, 0], `rotateX(90deg) translateZ(${P / 2}px)`], [[0, 1, 0], `rotateX(-90deg) translateZ(${P / 2}px)`],
    ];
    const ROT = {  // matrizes de 90° no mesmo sentido do rotate3d do CSS
      x: (s) => [[1, 0, 0], [0, 0, -s], [0, s, 0]],
      y: (s) => [[0, 0, s], [0, 1, 0], [-s, 0, 0]],
      z: (s) => [[0, -s, 0], [s, 0, 0], [0, 0, 1]],
    };
    const mul = (A, B) => A.map((l, i) => B[0].map((_, j) => l.reduce((t, _, k) => t + A[i][k] * B[k][j], 0)));
    const aplica = (M, v) => M.map((l) => Math.round(l[0] * v[0] + l[1] * v[1] + l[2] * v[2]));
    const m3d = (M) => `matrix3d(${M[0][0]},${M[1][0]},${M[2][0]},0,${M[0][1]},${M[1][1]},${M[2][1]},0,${M[0][2]},${M[1][2]},${M[2][2]},0,0,0,0,1)`;
    const EIXO = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] };
    const IDX = { x: 0, y: 1, z: 2 };

    const pecas = [];
    for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) {
      if (!x && !y && !z) continue;
      const el = document.createElement("div");
      el.className = "peca";
      FACES.forEach(([n, t]) => {
        const f = document.createElement("div");
        f.className = "face";
        f.style.transform = t;
        const fora = (n[0] && n[0] === x) || (n[1] && n[1] === y) || (n[2] && n[2] === z);
        if (fora) f.style.setProperty("--cor", CORES[(n[0] ? "x" + n[0] : n[1] ? "y" + n[1] : "z" + n[2])]);
        el.appendChild(f);
      });
      cena.appendChild(el);
      pecas.push({ el, pos: [x, y, z], R: [[1, 0, 0], [0, 1, 0], [0, 0, 1]] });
    }
    const desenhar = (p, extra = "") =>
      (p.el.style.transform = `${extra} translate3d(${p.pos[0] * P}px,${p.pos[1] * P}px,${p.pos[2] * P}px) ${m3d(p.R)}`);
    pecas.forEach((p) => desenhar(p));

    // tamanho dinâmico: o cubo encolhe até caber entre a borda da tela e o texto (com folga);
    // se ficar pequeno demais, some. Recalcula quando a janela muda de tamanho.
    const caixa = cena.parentElement;
    const texto = document.querySelector(".heroi-txt");
    const FOLGA = 40;          // px livres entre o cubo e o texto
    const MINIMA = 0.45;       // abaixo desta escala o cubo não encolhe mais: passa por trás do texto
    const ajustarTamanho = () => {
      caixa.style.setProperty("--escala", "1");
      let direita = 0;
      cena.querySelectorAll(".face").forEach((f) => { direita = Math.max(direita, f.getBoundingClientRect().right); });
      direita *= 1.08;  // margem para as camadas girando
      const limite = texto.getBoundingClientRect().left - FOLGA;
      // o centro do cubo fica em x = 0, então a borda direita é proporcional à escala
      const escala = direita > 0 ? Math.min(1, limite / direita) : 1;
      const atras = escala < MINIMA;   // não cabe ao lado do texto
      caixa.style.setProperty("--escala", String(atras ? 1 : escala));
      caixa.classList.toggle("atras-do-texto", atras);
    };
    ajustarTamanho();
    let tAjuste;
    window.addEventListener("resize", () => { clearTimeout(tAjuste); tAjuste = setTimeout(ajustarTamanho, 120); });

    const fixa = (mov) => {  // aplica o giro de 90° ao estado das peças da camada
      const M = ROT[mov.eixo](mov.sentido);
      pecas.filter((p) => p.pos[IDX[mov.eixo]] === mov.camada).forEach((p) => {
        p.pos = aplica(M, p.pos); p.R = mul(M, p.R); desenhar(p);
      });
    };
    const anima = (mov, ms) => new Promise((fim) => {
      const camada = pecas.filter((p) => p.pos[IDX[mov.eixo]] === mov.camada);
      const [ax, ay, az] = EIXO[mov.eixo];
      const t0 = performance.now();
      const passo = (t) => {
        const k = Math.min(1, (t - t0) / ms);
        const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;  // suaviza início e fim
        const ang = 90 * mov.sentido * e;
        camada.forEach((p) => desenhar(p, `rotate3d(${ax},${ay},${az},${ang}deg)`));
        if (k < 1) requestAnimationFrame(passo); else { fixa(mov); fim(); }
      };
      requestAnimationFrame(passo);
    });
    const embaralhar = (n) => {
      const movs = [];
      let anterior = "";
      while (movs.length < n) {
        const eixo = "xyz"[Math.floor(Math.random() * 3)];
        if (eixo === anterior) continue;
        anterior = eixo;
        movs.push({ eixo, camada: [-1, 0, 1][Math.floor(Math.random() * 3)], sentido: Math.random() < 0.5 ? 1 : -1 });
      }
      return movs;
    };
    const inverso = (movs) => movs.slice().reverse().map((m) => ({ ...m, sentido: -m.sentido }));
    const espera = (ms) => new Promise((r) => setTimeout(r, ms));
    const visivel = () => !document.hidden;

    let movs = embaralhar(20);
    movs.forEach(fixa);  // começa embaralhado
    if (!parado) {
      (async () => {
        for (;;) {
          await espera(900);
          for (const m of inverso(movs)) { while (!visivel()) await espera(500); await anima(m, 520); await espera(90); }
          await espera(2600);   // resolvido: pausa
          movs = embaralhar(20);
          for (const m of movs) { while (!visivel()) await espera(500); await anima(m, 170); }
        }
      })();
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
