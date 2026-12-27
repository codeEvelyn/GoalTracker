// Tema claro ou escuro.
// Sem escolha salva, o CSS segue o tema do sistema. Ao clicar no botão,
// a escolha fica guardada no navegador (localStorage) e passa a valer.

const raiz = document.documentElement;

const temaSalvo = localStorage.getItem("tema");
if (temaSalvo) raiz.dataset.tema = temaSalvo;

function temaAtual() {
  if (raiz.dataset.tema) return raiz.dataset.tema;
  return matchMedia("(prefers-color-scheme: dark)").matches ? "escuro" : "claro";
}

// O botão só existe depois que o HTML termina de carregar.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelector("#botao-tema")?.addEventListener("click", () => {
    const novoTema = temaAtual() === "escuro" ? "claro" : "escuro";
    raiz.dataset.tema = novoTema;
    localStorage.setItem("tema", novoTema);
  });
});
