**Português (PT-PT)** | [English](README.md)

# PulseTail — Visualizador de Logs em Tempo Real

Um visualizador de ficheiros de log em tempo real, leve e com múltiplos separadores para Windows, desenvolvido em Python e Tkinter.

![Pré-visualização do PulseTail](docs/preview.png)

## Funcionalidades

- **Leitura incremental em tempo real**: Monitoriza ficheiros de log em crescimento a partir do offset de bytes (lendo os últimos 512 KB na abertura inicial de ficheiros grandes), deteta truncagem/rotação de ficheiros e trata ficheiros em falta ou bloqueados sem falhas.
- **Área de trabalho com múltiplos separadores**: Indicadores de estado por separador (`unchanged`, `changed`, `error`), menu de contexto (`Close`, `Close Others`, `Close All`), posição configurável (`top` / `bottom`) e limiar de visibilidade (`always`, `at_least_one`, `at_least_two`).
- **Realce de linhas por regras**: Regras ordenadas com cores de texto e fundo personalizadas, `Ignore Case`, `Invert Match` e ativação/desativação individual (inclui regras predefinidas para `ERROR` e `INFO`).
- **Modo Follow Tail**: Deslocamento automático para as linhas mais recentes com desativação configurável (`never`, `on_select`, `on_scroll_or_select`), além de `Jump to Top` e `Jump to Bottom`.
- **Codificação e tipografia**: Suporte para `UTF-8` (com fallback para `cp1252`), `ANSI` (`cp1252`) e `ASCII`, bem como fonte, tamanho, espaçamento entre linhas, largura de tabulação, números de linha e quebra de linha configuráveis.
- **Gestão de janela e preferências**: Sempre no topo (*always-on-top*), ocultar menu principal, predefinições de mosaico vertical (`Top Half`, `Bottom Half`, `1 Top Third`, `2 Middle Third`, `3 Bottom Third`), histórico de ficheiros recentes e persistência em JSON (`%APPDATA%\PulseTail\preferences.json`) ou Registo do Windows (`HKCU\Software\PulseTail`).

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
