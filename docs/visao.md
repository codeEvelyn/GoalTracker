# Visão do Painel 2027

> Rascunho em discussão. Descreve aonde o projeto quer chegar, não o que já
> está pronto. O andamento está no [README](../README.md), e as ideias soltas,
> em [ideias.md](ideias.md).

## Em uma frase

Um espaço onde você não só acompanha suas metas: você faz elas ali dentro, e o
progresso se registra sozinho.

## O ciclo

Tudo no app serve a este ciclo:

1. **Planejar:** definir a meta, o prazo e os passos para chegar lá.
2. **Fazer:** ler, estudar ou se organizar dentro do próprio app.
3. **Registrar:** o app anota o progresso do que foi feito nele.
4. **Revisar:** ver se está no ritmo e decidir o próximo passo.

## Por que não usar o Notion?

O Notion guarda metas muito bem, e a interface daqui é parecida de propósito. A
diferença está no que acontece com os números:

- o painel já vem pronto para metas, sem montar tabelas e fórmulas;
- calcula o ritmo e diz quanto falta por semana;
- no futuro, a atividade acontece no app e conta para a meta sem anotação;
- as contas são feitas por código testado, e a ajudante parte desses números.

## O mapa

Um app só, com espaços dentro dele.

```
                 CENTRAL
  metas · hábitos · plano de ação · progresso
     ↑          ↑          ↑          ↑
   Livros     Focar     Guardar     Criar
```

**Regra principal:** os espaços avisam a central, e a central não depende deles.
O Livros diz "terminou 1 livro", e a central atualiza a meta. Assim, um espaço
novo não exige mudar os outros.

| Parte | O que a pessoa faz | O que o app registra sozinho |
|---|---|---|
| **Central** | Vê o progresso, segue o plano e marca os hábitos da semana | O ritmo e a situação de cada meta |
| **Livros** | Organiza a estante, lê e ouve | Páginas, tempo e livros concluídos |
| **Focar** | Estuda com timer e, se quiser, um vídeo do YouTube ao lado | Horas de estudo por tema |
| **Guardar** | Digita quanto guardou, simula e vê gráficos | Nada: o valor é digitado |
| **Criar** | Organiza ideias e o calendário de posts | Posts marcados como feitos |

A ajudante não é um espaço. Ela lê a central e abre o guia mais
próximo da pergunta, junto com uma análise dos números da meta, de graça e sem
internet. A conversa com IA existe
como opção para quem quiser ligar.

## Por que um app só?

Vários apps significariam vários logins, bancos e publicações para manter, antes
de existir o primeiro usuário. Com espaços bem separados por dentro, um deles
ainda pode virar um app próprio no futuro, se crescer muito.

## Limites conhecidos

Pesquisados em dezembro de 2026. Vale conferir de novo antes de construir.

- **Livros gratuitos:** são, na maioria, clássicos em domínio público. É preciso
  conferir se cada obra está em domínio público no Brasil. O Project Gutenberg
  [bloqueia acesso automático ao site](https://www.gutenberg.org/policy/robot_access),
  então a ideia é começar com uma estante pequena e escolhida à mão.
- **Livros comprados:** a maioria dos livros Kindle tem proteção (DRM) e só abre
  no Kindle. Os que são [vendidos sem DRM](https://kdp.amazon.com/en_US/help/topic/GDDXGH9VR22ACM8U)
  podem ser baixados em EPUB ou PDF por quem comprou.
- **YouTube:** o vídeo precisa ficar visível. As regras
  [proíbem separar o áudio e tocar em segundo plano](https://developers.google.com/youtube/terms/developer-policies-guide).
- **Números do YouTube:** as regras da API
  [não deixam](https://developers.google.com/youtube/terms/developer-policies) guardar
  números públicos por mais de 30 dias nem criar métricas próprias com eles. Por
  isso, o radar busca na hora, mostra e não grava nada.
- **Social Blade:** o acesso aos dados é pago por consulta, na
  [API para empresas](https://socialblade.com/business-api). Fica de fora por enquanto.
- **Skoob e Audible:** não encontrei API oficial. Ferramentas de terceiros podem
  parar de funcionar ou pedir o login da pessoa, então ficam de fora.
- **Preços da Amazon:** a API exige
  [10 vendas qualificadas nos últimos 30 dias](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/migrating-to-creatorsapi-from-paapi).
- **Links de afiliada:** se existirem, a pessoa precisa ser avisada.

## Princípios

- **Um espaço por vez**, pequeno e completo, antes de começar o próximo.
- **Visual limpo:** o mesmo estilo em todos os espaços, com tema claro e escuro.
- **Dados da pessoa:** o banco e as chaves nunca vão para o repositório, e ela
  decide o que é enviado para a IA.
- **Código que dá para explicar:** a solução simples vem antes da sofisticada.
