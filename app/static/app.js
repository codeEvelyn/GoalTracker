// Interações das páginas. Sem framework: cada bloco procura os elementos de que
// precisa e, se a página não os tiver, não faz nada.

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

// ---------- Confirmar antes de excluir ----------
// Uso: <form data-confirma="Pergunta?">
// Escuta a página toda, para valer também em formulários que entrarem nela depois.
document.addEventListener("submit", (evento) => {
  const pergunta = evento.target.dataset.confirma;
  if (pergunta && !confirm(pergunta)) evento.preventDefault();
});

// ---------- Avisar que está esperando uma resposta ----------
// Uso: <form data-espera="Pensando…">. Também evita enviar duas vezes.
for (const formulario of document.querySelectorAll("form[data-espera]")) {
  formulario.addEventListener("submit", () => {
    const botao = formulario.querySelector('button[type="submit"]');
    botao.disabled = true;
    const status = formulario.querySelector("[data-status]");
    if (status) {
      status.textContent = formulario.dataset.espera;
      status.classList.add("esperando");
    } else {
      botao.textContent = formulario.dataset.espera;
    }
  });
}

// Ao usar o botão voltar, o navegador pode mostrar a página como ela estava,
// com o botão ainda desligado. Recarregar resolve.
addEventListener("pageshow", (evento) => {
  if (evento.persisted) location.reload();
});

// ---------- Assuntos enquanto a pessoa digita ----------
// Uso: <form data-sugestoes="/endereco">. A busca é feita pelo Python; aqui só
// se desenha a lista e se cuida do teclado.
for (const caixa of document.querySelectorAll("form[data-sugestoes]")) {
  const campo = caixa.querySelector("textarea");
  const lista = document.createElement("ul");
  lista.id = "assuntos-sugeridos";
  lista.className = "sugestoes";
  lista.hidden = true;
  lista.setAttribute("role", "listbox");
  lista.setAttribute("aria-label", "Assuntos parecidos");
  caixa.querySelector(".caixa-ajudante-linha").after(lista);

  campo.setAttribute("role", "combobox");
  campo.setAttribute("aria-autocomplete", "list");
  campo.setAttribute("aria-controls", lista.id);
  campo.setAttribute("autocomplete", "off");

  let marcada = -1; // qual opção está escolhida com as setas; -1 é nenhuma
  let ultimoPedido = 0;
  let espera;

  const marcar = (numero) => {
    marcada = numero;
    [...lista.children].forEach((opcao, i) => opcao.setAttribute("aria-selected", i === marcada));
    if (marcada >= 0) campo.setAttribute("aria-activedescendant", lista.children[marcada].id);
    else campo.removeAttribute("aria-activedescendant");
  };

  const fechar = () => {
    // Cancela a busca que estiver a caminho; senão, ela reabriria a lista depois.
    clearTimeout(espera);
    ultimoPedido++;
    lista.hidden = true;
    campo.setAttribute("aria-expanded", "false");
    marcar(-1);
  };

  const escolher = (titulo) => {
    campo.value = titulo;
    fechar();
    caixa.requestSubmit();
  };

  const desenhar = (assuntos) => {
    // textContent, e não innerHTML: o texto nunca vira código.
    lista.replaceChildren(
      ...assuntos.map(({ titulo, assunto }, i) => {
        const opcao = document.createElement("li");
        opcao.id = `assunto-${i}`;
        opcao.setAttribute("role", "option");
        const nome = document.createElement("span");
        nome.textContent = titulo;
        const grupo = document.createElement("small");
        grupo.textContent = assunto;
        opcao.append(nome, grupo);
        // mousedown acontece antes de o campo perder o foco e fechar a lista.
        opcao.addEventListener("mousedown", (evento) => {
          evento.preventDefault();
          escolher(titulo);
        });
        return opcao;
      }),
    );
    marcar(-1);
    lista.hidden = assuntos.length === 0;
    campo.setAttribute("aria-expanded", String(!lista.hidden));
  };

  const procurar = async () => {
    if (campo.value.trim().length < 2) return fechar();
    const pedido = ++ultimoPedido;
    try {
      const endereco = `${caixa.dataset.sugestoes}?${new URLSearchParams({ texto: campo.value })}`;
      const assuntos = await (await fetch(endereco)).json();
      // Se a pessoa continuou digitando ou saiu do campo, esta resposta já não vale.
      if (pedido === ultimoPedido) desenhar(assuntos);
    } catch {
      // Sem sugestões, a caixa continua funcionando com o Enter.
    }
  };

  campo.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(procurar, 120);
  });
  campo.addEventListener("blur", fechar);

  // Este bloco vem antes de "Caixa da ajudante" para o Enter escolher um assunto
  // marcado em vez de enviar o texto: vale quem se inscreveu primeiro.
  campo.addEventListener("keydown", (evento) => {
    const total = lista.children.length;
    if (lista.hidden || total === 0) return;
    if (evento.key === "ArrowDown") marcar((marcada + 1) % total);
    else if (evento.key === "ArrowUp") marcar(marcada <= 0 ? total - 1 : marcada - 1);
    else if (evento.key === "Escape") fechar();
    else if (evento.key === "Enter" && marcada >= 0) {
      evento.stopImmediatePropagation();
      escolher(lista.children[marcada].firstChild.textContent);
    } else return;
    evento.preventDefault();
  });
}

// ---------- Caixa da ajudante ----------
for (const caixa of document.querySelectorAll(".caixa-ajudante")) {
  const campo = caixa.querySelector("textarea");

  // Enter envia; Shift + Enter pula linha.
  campo.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
      evento.preventDefault();
      caixa.requestSubmit();
    }
  });

  for (const pronta of caixa.querySelectorAll("[data-pergunta]")) {
    pronta.addEventListener("click", () => {
      campo.value = pronta.dataset.pergunta;
      campo.focus();
    });
  }
}

// ---------- Criar escrevendo uma frase ----------
// Uso: <form data-entende="/endereco">. Quem entende a frase é o Python
// (app/interpretar.py); aqui só se desenha o que ele respondeu.
for (const caixa of document.querySelectorAll("form[data-entende]")) {
  const campo = caixa.querySelector("textarea");
  const lista = caixa.querySelector("[data-entendido]");
  const icones = caixa.querySelector("use").getAttribute("href").split("#")[0];
  let ultimoPedido = 0;
  let espera;

  // textContent, e não innerHTML: o texto da pessoa nunca vira código.
  const criar = (etiqueta, classe, texto) => {
    const elemento = document.createElement(etiqueta);
    elemento.className = classe;
    elemento.textContent = texto;
    return elemento;
  };

  const desenharIcone = (nome) => {
    const [svg, use] = ["svg", "use"].map((e) => document.createElementNS("http://www.w3.org/2000/svg", e));
    svg.setAttribute("class", "icone");
    svg.setAttribute("aria-hidden", "true");
    use.setAttribute("href", `${icones}#${nome}`);
    svg.append(use);
    return svg;
  };

  // Mesmo desenho de caixa_de_criar, em _partes.html.
  const desenharIdeias = (item) => {
    const prontas = criar("div", "prontas", "");
    for (const ideia of item.ideias) {
      const botao = criar("button", "pronta", ideia);
      botao.type = "button";
      botao.dataset.ideia = ideia;
      botao.dataset.noLugarDe = item.texto;
      prontas.append(botao);
    }
    const detalhes = criar("a", "pronta", "Definir com detalhes");
    detalhes.href = `${caixa.dataset.detalhes}?${new URLSearchParams({ nome: item.nome })}`;
    prontas.append(detalhes);
    const linha = criar("li", "incompleto duvida", `“${item.texto}”: ${item.dica}`);
    linha.append(prontas);
    return linha;
  };

  const desenharLinha = (item) => {
    if (!item.entendi && item.nome) return desenharIdeias(item);
    if (!item.entendi) return criar("li", "duvida suave", `Não entendi “${item.texto}”. ${item.dica}`);
    const texto = criar("span", "entendido-texto", "");
    texto.append(criar("strong", "", item.nome));
    if (item.sugerido) texto.append(" ", criar("span", "etiqueta", "Sugestão"));
    texto.append(criar("span", "suave", item.detalhe));
    if (item.observacao) texto.append(criar("span", "suave", item.observacao));
    const linha = criar("li", "", "");
    linha.append(desenharIcone(item.icone), texto);
    return linha;
  };

  const atualizar = async () => {
    const pedido = ++ultimoPedido;
    try {
      const endereco = `${caixa.dataset.entende}?${new URLSearchParams({ texto: campo.value })}`;
      const resposta = await fetch(endereco);
      const itens = resposta.ok ? await resposta.json() : [];
      // Se a pessoa continuou digitando, uma resposta mais nova está a caminho.
      if (pedido === ultimoPedido) lista.replaceChildren(...itens.map(desenharLinha));
    } catch {
      // Sem a prévia, a caixa continua funcionando com o Enter.
    }
  };
  campo.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(atualizar, 150);
  });

  // A ideia só preenche a caixa: a pessoa ainda pode mudar o número antes de criar.
  lista.addEventListener("click", (evento) => {
    const { ideia, noLugarDe } = evento.target.dataset;
    if (!ideia) return;
    const cabe = campo.value.includes(noLugarDe);
    campo.value = cabe ? campo.value.replace(noLugarDe, () => ideia) : ideia;
    campo.focus();
    atualizar();
  });

  // Apertar Enter duas vezes seguidas criaria tudo em dobro.
  let enviando = false;
  caixa.addEventListener("submit", (evento) => {
    if (enviando) evento.preventDefault();
    enviando = true;
  });
}

// ---------- Adicionar fotos ao vision board ----------
// Uso: <form data-fotos>. As fotos vão assim que são escolhidas, soltas em qualquer
// ponto da página ou coladas com Ctrl + V.
const envioDeFotos = document.querySelector("form[data-fotos]");
if (envioDeFotos) {
  const campo = envioDeFotos.querySelector('input[type="file"]');

  // O tamanho vai junto para o mural reservar o espaço certo de cada foto. Mede uma
  // por vez: várias fotos de celular abertas ao mesmo tempo ocupam muita memória.
  const medir = async (arquivo) => {
    try {
      const foto = await createImageBitmap(arquivo);
      const medida = `${foto.width}x${foto.height}`;
      foto.close();
      return medida;
    } catch {
      return ""; // não é uma foto; quem recusa é o Python
    }
  };

  const enviar = async () => {
    if (campo.files.length === 0) return; // a pessoa abriu a janela e desistiu
    envioDeFotos.querySelector("[data-status]").textContent = "Enviando…";
    const medidas = [];
    for (const arquivo of campo.files) medidas.push(await medir(arquivo));
    envioDeFotos.elements.medidas.value = medidas.join(",");
    envioDeFotos.requestSubmit();
  };
  campo.addEventListener("change", enviar);

  // Texto arrastado ou colado segue o caminho normal, por exemplo até a legenda.
  const receber = (evento, dados) => {
    if (!dados?.files.length) return;
    evento.preventDefault();
    campo.files = dados.files;
    enviar();
  };
  const arrastar = (evento, sobre) => {
    if (!evento.dataTransfer?.types.includes("Files")) return;
    evento.preventDefault(); // sem isto, soltar a foto abriria ela no lugar do app
    envioDeFotos.classList.toggle("arrastando", sobre);
  };
  addEventListener("dragover", (evento) => arrastar(evento, true));
  addEventListener("dragleave", (evento) => arrastar(evento, false));
  addEventListener("drop", (evento) => {
    arrastar(evento, false);
    receber(evento, evento.dataTransfer);
  });
  addEventListener("paste", (evento) => receber(evento, evento.clipboardData));
}

// ---------- Escolher fotos da web ----------
// Uso: <form data-adicionar>. Sem isto a página recarregaria a cada foto; assim, dá
// para escolher várias seguidas e ver o mural crescer.
const escolhaDaWeb = document.querySelector("form[data-adicionar]");
escolhaDaWeb?.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const botao = evento.submitter;
  const dados = new URLSearchParams(new FormData(escolhaDaWeb, botao));
  const status = escolhaDaWeb.querySelector("[data-status]");
  botao.disabled = true;
  status.textContent = "Adicionando…";
  try {
    const resposta = await fetch(escolhaDaWeb.action, { method: "POST", body: dados });
    const pagina = new DOMParser().parseFromString(await resposta.text(), "text/html");
    if (resposta.ok) {
      document.querySelector(".mural").replaceWith(pagina.querySelector(".mural"));
      status.textContent = "Pronto, está no seu mural.";
    } else {
      botao.disabled = false;
      status.textContent = pagina.querySelector(".erro, .frase")?.textContent ?? "Não deu para adicionar.";
    }
  } catch {
    botao.disabled = false;
    status.textContent = "Não deu para adicionar. Tente de novo.";
  }
});

// ---------- Atualizar um pedaço da página ao mudar uma escolha ----------
// Uso: <select data-atualiza=".parte">. Busca a página nova e troca só essa parte,
// sem recarregar: a rolagem e o foco ficam onde estavam.
let ultimaTroca = 0;
document.addEventListener("change", async (evento) => {
  const parte = evento.target.dataset?.atualiza;
  if (!parte) return;

  const formulario = evento.target.form;
  const endereco = `${location.pathname}?${new URLSearchParams(new FormData(formulario))}`;
  const troca = ++ultimaTroca;
  try {
    const resposta = await fetch(endereco);
    if (!resposta.ok) throw new Error(resposta.status);
    const pagina = new DOMParser().parseFromString(await resposta.text(), "text/html");
    // Com as setas do teclado, dá para mudar várias vezes seguidas: vale a última.
    if (troca !== ultimaTroca) return;
    document.querySelector(parte).replaceWith(pagina.querySelector(parte));
    history.replaceState(null, "", endereco);
    document.querySelector(`select[data-atualiza="${parte}"]`).focus({ preventScroll: true });
  } catch {
    location.assign(endereco); // se algo der errado, abre a página do jeito comum
  }
});

// ---------- Voltar para o mesmo ponto depois de um formulário ----------
// Salvar recarrega a página. Aqui ela guarda a rolagem, os blocos abertos e, para
// quem usa o teclado, o botão em foco. Se a página que voltar for a mesma, põe tudo
// no lugar.
document.addEventListener("submit", (evento) => {
  if (evento.defaultPrevented || evento.target.method !== "post") return;
  const abertos = [...document.querySelectorAll("details[open][id]")].map((bloco) => bloco.id);
  const foco = document.querySelector("button:focus-visible")?.getAttribute("aria-label");
  sessionStorage.setItem("lugar", JSON.stringify({ pagina: location.pathname, y: scrollY, abertos, foco }));
});

const lugar = JSON.parse(sessionStorage.getItem("lugar"));
sessionStorage.removeItem("lugar");
if (lugar?.pagina === location.pathname && !location.hash) {
  for (const id of lugar.abertos) document.getElementById(id)?.setAttribute("open", "");
  scrollTo({ top: lugar.y, behavior: "instant" });
  const botoes = [...document.querySelectorAll("button[aria-label]")];
  if (lugar.foco) botoes.find((b) => b.getAttribute("aria-label") === lugar.foco)?.focus({ preventScroll: true });
}

// ---------- Prévia ao definir uma meta ----------
// A conta é feita pelo Python (a mesma função das outras telas), e não aqui.
const definicao = document.querySelector("form[data-previa]");
if (definicao) {
  const texto = definicao.querySelector("[data-previa-texto]");
  const campos = ["valor_inicial", "alvo", "data_inicio", "prazo", "unidade"];
  let ultimoPedido = 0;

  const atualizar = async () => {
    const valores = new URLSearchParams(campos.map((nome) => [nome, definicao.elements[nome].value]));
    if (!valores.get("alvo") || !valores.get("data_inicio") || !valores.get("prazo")) {
      texto.textContent = "";
      return;
    }
    const pedido = ++ultimoPedido;
    const resposta = await fetch(`${definicao.dataset.previa}?${valores}`);
    // Se a pessoa continuou digitando, uma resposta mais nova está a caminho.
    if (pedido === ultimoPedido) texto.textContent = resposta.ok ? await resposta.text() : "";
  };
  definicao.addEventListener("input", (evento) => {
    if (campos.includes(evento.target.name)) atualizar();
  });
  atualizar();
}

// ---------- Simulador "E se…" ----------
const simulador = document.querySelector(".simulador");
if (simulador) {
  const controle = simulador.querySelector("input");
  const { falta, prazo, inicio } = simulador.dataset;
  const UM_DIA = 24 * 60 * 60 * 1000;

  const simular = () => {
    const porSemana = Number(controle.value);
    const dias = Math.ceil((Number(falta) / porSemana) * 7 - 1e-6);
    const chegada = new Date(Date.parse(inicio) + dias * UM_DIA);
    const folga = Math.round((Date.parse(prazo) - chegada) / UM_DIA);

    const numero = porSemana.toLocaleString("pt-BR");
    const { unidade, singular } = controle.dataset;
    simulador.querySelector("[data-valor]").textContent =
      unidade === "R$" ? `R$ ${numero}` : `${numero} ${porSemana === 1 ? singular : unidade}`;
    // As datas estão em UTC; ler em UTC evita mostrar o dia anterior.
    simulador.querySelector("[data-chegada]").textContent =
      `${chegada.getUTCDate()} ${MESES[chegada.getUTCMonth()]} ${chegada.getUTCFullYear()}`;

    const quantos = Math.abs(folga) === 1 ? "1 dia" : `${Math.abs(folga)} dias`;
    simulador.querySelector("[data-folga]").textContent =
      folga === 0 ? "No dia do prazo" : `${quantos} ${folga > 0 ? "antes" : "depois"} do prazo`;
  };
  controle.addEventListener("input", simular);
  simular();
}

// ---------- Abrir o bloco apontado pelo endereço, como #historico ----------
if (location.hash) {
  const alvo = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (alvo instanceof HTMLDetailsElement) alvo.open = true;
}
