**Português (PT-PT)** | [English](README.md)

# PulseTail — Visualizador de Logs em Tempo Real

Um visualizador de ficheiros de log em tempo real, leve e com múltiplos separadores para Windows, desenvolvido em Python e Tkinter.

![Pré-visualização do PulseTail — Tema Claro e Pesquisa Regex](docs/preview.png)

![Pré-visualização do PulseTail — Tema Tokyo Night e Filtro em Tempo Real](docs/preview-dark.png)

### Demonstrações Animadas

![Demo do PulseTail — Grupos de Separadores e Quick Switcher Ctrl+P](docs/demo-groups.gif)

![Demo do PulseTail — 9 Temas Integrados](docs/demo-themes.gif)

## Funcionalidades

- **Leitura incremental em tempo real**: Monitoriza ficheiros de log em crescimento a partir do offset de bytes (lendo os últimos 512 KB na abertura inicial de ficheiros grandes), deteta truncagem/rotação de ficheiros, aplica um limite configurável de linhas em memória (`max_lines`, por omissão `50.000`) e trata ficheiros em falta ou bloqueados sem falhas.
- **Pesquisa e filtragem em tempo real**: Barra integrada (`Ctrl+F` para localizar, `Ctrl+Shift+F` para filtrar) com opções `Aa` (maiúsculas/minúsculas), `.*` (expressões regulares) e `Filter`, contador de ocorrências, navegação com `F3`/`Shift+F3` e acompanhamento em direto mantendo os números de linha originais.
- **Temas e interface adaptada**: 9 temas integrados (`Light`, `Dark`, `Catppuccin Mocha`, `Catppuccin Latte`, `Dracula`, `Nord`, `Tokyo Night`, `One Dark`, `Gruvbox Dark`) com barra de título escura no Windows (DWM), menus/popups estilizados e adaptação automática das cores de realce predefinidas.
- **Múltiplos separadores, grupos coloridos e menus de contexto**: Indicadores de estado por separador (`unchanged`, `changed`, `error`), reordenação suave estilo Chrome sem cintilação, tooltips, fecho com botão do meio, grupos de separadores com código de cores, pills de filtro tonalizadas, barra colorida no topo e *drag-to-group*, menus de contexto no separador e no texto (`Reload`, `Clear View`, `Copy`, `Select All`, `Copy Full Path`, `Copy File` nativo para a área de transferência do Windows via `CF_HDROP`, `Open Containing Folder`, `Move Left`, `Move Right`, `Close`, `Close Others`, `Close All`), posição configurável (`top` / `bottom`) e limiar de visibilidade (`always`, `at_least_one`, `at_least_two`).
- **Realce de linhas por regras**: Regras ordenadas com cores de texto e fundo personalizadas, `Ignore Case`, `Invert Match`, `Use Regex` (com validação) e ativação/desativação individual (inclui regras predefinidas para `ERROR` e `INFO`).
- **Follow Tail e navegação rápida**: Deslocamento automático para as linhas mais recentes com desativação configurável (`never`, `on_select`, `on_scroll_or_select`), `Clear View` (`Ctrl+L`), `Reload` (`F5`), `Jump to Top`, `Jump to Bottom`, Quick Tab Switcher (`Ctrl+P` por nome, caminho ou grupo) e atalhos entre separadores (`Ctrl+Tab`, `Ctrl+Shift+Tab`, `Ctrl+1`–`Ctrl+9`).
- **Codificação, arrastar-e-largar e tipografia**: Suporte para `UTF-8` (com fallback para `cp1252`), `ANSI` (`cp1252`) e `ASCII` com memorização de codificação por ficheiro na sessão, suporte nativo para arrastar e largar ficheiros no Windows (`WM_DROPFILES`), além de fonte, tamanho, espaçamento entre linhas, largura de tabulação, números de linha e quebra de linha configuráveis.
- **Gestão de janela, preferências e auto-updater**: Sempre no topo (*always-on-top*), ocultar menu principal (`Alt+M`), predefinições de mosaico vertical (`Top Half`, `Bottom Half`, `1 Top Third`, `2 Middle Third`, `3 Bottom Third`), histórico de ficheiros recentes, auto-updater integrado via GitHub Releases com reinício automático no Windows e persistência em JSON (`%APPDATA%\PulseTail\preferences.json`) ou Registo do Windows (`HKCU\Software\PulseTail`).

## Atalhos de Teclado

| Atalho | Ação |
| :--- | :--- |
| `Ctrl+O` | Abrir ficheiro(s) de log |
| `Ctrl+W` / `Botão do meio` | Fechar separador ativo ou clicado |
| `Ctrl+P` | Abrir Quick Tab Switcher (pesquisar por nome, caminho ou grupo) |
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | Alternar para o separador seguinte / anterior |
| `Ctrl+Shift+Left` / `Ctrl+Shift+Right` | Mover separador ativo para a esquerda / direita (também `Ctrl+Shift+PageUp` / `PageDown`) |
| `Ctrl+1` – `Ctrl+9` | Saltar para o separador 1–9 |
| `Ctrl+F` | Abrir barra de pesquisa (`Find`) |
| `Ctrl+Shift+F` | Abrir barra de filtragem (`Filter`) |
| `F3` / `Shift+F3` | Ocorrência seguinte / anterior |
| `Ctrl+L` | Limpar vista atual (`Clear View`) |
| `F5` | Recarregar ficheiro do separador ativo |
| `Ctrl+C` / `Ctrl+A` | Copiar seleção / Selecionar tudo |
| `Alt+M` | Mostrar ou ocultar o menu principal |

## Instalação

### Transferir Executável
Transfere o `PulseTail.exe` mais recente a partir da página de [Releases do GitHub](../../releases).

### Compilar a partir do Código-Fonte
Requer **Python 3.12** ou superior e **PyInstaller**:

```powershell
git clone https://github.com/ultronxcore-art/pulsetail.git
cd pulsetail
python -m pip install pyinstaller
pyinstaller --clean --noconfirm PulseTail.spec
```

O executável compilado será gerado em `dist\PulseTail.exe`.

## Utilização

### Modo Gráfico (GUI)
Executa o `PulseTail.exe` sem argumentos (ou faz duplo clique) para abrir a interface gráfica. Também podes executar diretamente com Python:

```powershell
python main.py
```

### Opções da Linha de Comandos (CLI)
Passa caminhos de ficheiros de log e opções de janela/configuração no arranque:

```powershell
# Abrir um ou mais ficheiros de log no arranque
.\PulseTail.exe C:\logs\app.log C:\logs\error.log

# Carregar um ficheiro JSON de preferências personalizado
.\PulseTail.exe --config .\custom-prefs.json C:\logs\app.log

# Organizar duas instâncias em mosaico vertical (metade superior e inferior)
.\PulseTail.exe --tile-window-count 2 --tile-window-index 0 C:\logs\app.log
.\PulseTail.exe --tile-window-count 2 --tile-window-index 1 C:\logs\error.log

# Definir geometria e estado inicial da janela
.\PulseTail.exe --window-position 100,100,1200,800 --window-state normal C:\logs\app.log
```

#### Opções da CLI

| Opção | Descrição |
| :--- | :--- |
| `files` | Um ou mais ficheiros de log a abrir no arranque |
| `--config <caminho>` | Caminho para um ficheiro JSON de preferências |
| `--tile-window-count <n>` | Número de janelas em mosaico |
| `--tile-window-index <i>` | Índice (base 0) desta janela em mosaico |
| `--window-position <x,y,w,h>` | Geometria explícita da janela no formato `x,y,width,height` |
| `--window-state <estado>` | Estado inicial da janela: `normal`, `maximized` ou `minimized` |

## Desenvolvimento

Executar os testes:

```powershell
python -m unittest discover -s tests -v
```
