(function () {
  "use strict";

  const REPO_OWNER = "ultronxcore-art";
  const REPO_NAME = "pulsetail";
  const RELEASES_API_URL = `https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/releases/latest`;
  const RELEASES_FALLBACK_URL = `https://github.com/${REPO_OWNER}/${REPO_NAME}/releases/latest`;
  const DEFAULT_VERSION = "v1.0.6";

  // Exact ThemePalette values from pulsetail/ui/theme.py
  const THEMES = {
    tokyo_night: {
      label: "Tokyo Night", isDark: true,
      bgRoot: "#16161E", bgSurface: "#1F2335", bgElevated: "#292E42", bgEditor: "#1A1B26", bgGutter: "#16161E",
      fgPrimary: "#C0CAF5", fgMuted: "#737AA2", fgGutter: "#565F89", accent: "#7AA2F7", accentFg: "#16161E",
      border: "#3B4261", statusUnchanged: "#9ECE6A", statusChanged: "#E0AF68", statusError: "#F7768E",
      bgEmpty: "#16161E", bgInfoBar: "#24283B",
      hlErrorFg: "#F7768E", hlErrorBg: "#361E2B", hlInfoFg: "#7DCFFF", hlInfoBg: "#1B2E42",
      hlWarnFg: "#E0AF68", hlWarnBg: "#352B1E",
      statusErrorBg: "#361E2B", statusErrorFg: "#F7768E",
      searchMatchBg: "#473B23", searchMatchFg: "#E0AF68",
      searchCurrentBg: "#7AA2F7", searchCurrentFg: "#16161E"
    },
    light: {
      label: "Light", isDark: false,
      bgRoot: "#F0F0F0", bgSurface: "#F0F0F0", bgElevated: "#FFFFFF", bgEditor: "#FFFFFF", bgGutter: "#F5F5F5",
      fgPrimary: "#111111", fgMuted: "#555555", fgGutter: "#808080", accent: "#0066CC", accentFg: "#FFFFFF",
      border: "#C8C8C8", statusUnchanged: "#2E7D32", statusChanged: "#ED6C02", statusError: "#D32F2F",
      bgEmpty: "#A0A0A0", bgInfoBar: "#FFF9C4",
      hlErrorFg: "#800000", hlErrorBg: "#FFD2D2", hlInfoFg: "#055160", hlInfoBg: "#CFF4FC",
      hlWarnFg: "#7C4A03", hlWarnBg: "#FEF3C7",
      statusErrorBg: "#FEE2E2", statusErrorFg: "#991B1B",
      searchMatchBg: "#FEF08A", searchMatchFg: "#111111",
      searchCurrentBg: "#F59E0B", searchCurrentFg: "#111111"
    },
    dark: {
      label: "Dark", isDark: true,
      bgRoot: "#0B1120", bgSurface: "#162032", bgElevated: "#24324A", bgEditor: "#0F172A", bgGutter: "#111827",
      fgPrimary: "#F1F5F9", fgMuted: "#94A3B8", fgGutter: "#64748B", accent: "#38BDF8", accentFg: "#0F172A",
      border: "#3B4D6B", statusUnchanged: "#22C55E", statusChanged: "#F59E0B", statusError: "#EF4444",
      bgEmpty: "#0B1120", bgInfoBar: "#172554",
      hlErrorFg: "#FCA5A5", hlErrorBg: "#450A0A", hlInfoFg: "#7DD3FC", hlInfoBg: "#0C2D48",
      hlWarnFg: "#FCD34D", hlWarnBg: "#33250E",
      statusErrorBg: "#450A0A", statusErrorFg: "#FCA5A5",
      searchMatchBg: "#78350F", searchMatchFg: "#FEF3C7",
      searchCurrentBg: "#0284C7", searchCurrentFg: "#FFFFFF"
    },
    catppuccin_mocha: {
      label: "Catppuccin Mocha", isDark: true,
      bgRoot: "#11111B", bgSurface: "#181825", bgElevated: "#313244", bgEditor: "#1E1E2E", bgGutter: "#181825",
      fgPrimary: "#CDD6F4", fgMuted: "#A6ADC8", fgGutter: "#6C7086", accent: "#CBA6F7", accentFg: "#11111B",
      border: "#45475A", statusUnchanged: "#A6E3A1", statusChanged: "#F9E2AF", statusError: "#F38BA8",
      bgEmpty: "#11111B", bgInfoBar: "#26273B",
      hlErrorFg: "#F38BA8", hlErrorBg: "#3A1E2B", hlInfoFg: "#89DCEB", hlInfoBg: "#1B323D",
      hlWarnFg: "#F9E2AF", hlWarnBg: "#352D22",
      statusErrorBg: "#3A1E2B", statusErrorFg: "#F38BA8",
      searchMatchBg: "#493B2A", searchMatchFg: "#F9E2AF",
      searchCurrentBg: "#89B4FA", searchCurrentFg: "#11111B"
    },
    catppuccin_latte: {
      label: "Catppuccin Latte", isDark: false,
      bgRoot: "#DCE0E8", bgSurface: "#E6E9EF", bgElevated: "#FFFFFF", bgEditor: "#EFF1F5", bgGutter: "#E6E9EF",
      fgPrimary: "#4C4F69", fgMuted: "#6C6F85", fgGutter: "#8C8FA1", accent: "#8839EF", accentFg: "#FFFFFF",
      border: "#BCC0CC", statusUnchanged: "#40A02B", statusChanged: "#DF8E1D", statusError: "#D20F39",
      bgEmpty: "#DCE0E8", bgInfoBar: "#EFE4C8",
      hlErrorFg: "#D20F39", hlErrorBg: "#F5D0D8", hlInfoFg: "#046E9C", hlInfoBg: "#D4ECFA",
      hlWarnFg: "#8F5300", hlWarnBg: "#F9E6C4",
      statusErrorBg: "#F5D0D8", statusErrorFg: "#D20F39",
      searchMatchBg: "#F5E0A3", searchMatchFg: "#4C4F69",
      searchCurrentBg: "#FE640B", searchCurrentFg: "#FFFFFF"
    },
    dracula: {
      label: "Dracula", isDark: true,
      bgRoot: "#191A21", bgSurface: "#21222C", bgElevated: "#343746", bgEditor: "#282A36", bgGutter: "#21222C",
      fgPrimary: "#F8F8F2", fgMuted: "#9EA8C7", fgGutter: "#6272A4", accent: "#BD93F9", accentFg: "#21222C",
      border: "#44475A", statusUnchanged: "#50FA7B", statusChanged: "#FFB86C", statusError: "#FF5555",
      bgEmpty: "#191A21", bgInfoBar: "#2F2B47",
      hlErrorFg: "#FF6E6E", hlErrorBg: "#43232D", hlInfoFg: "#8BE9FD", hlInfoBg: "#213845",
      hlWarnFg: "#FFB86C", hlWarnBg: "#3B2D24",
      statusErrorBg: "#43232D", statusErrorFg: "#FF6E6E",
      searchMatchBg: "#4D4226", searchMatchFg: "#F1FA8C",
      searchCurrentBg: "#BD93F9", searchCurrentFg: "#21222C"
    },
    nord: {
      label: "Nord", isDark: true,
      bgRoot: "#20252E", bgSurface: "#272D38", bgElevated: "#3B4252", bgEditor: "#2E3440", bgGutter: "#272D38",
      fgPrimary: "#ECEFF4", fgMuted: "#AEB8CA", fgGutter: "#67738B", accent: "#88C0D0", accentFg: "#242933",
      border: "#4C566A", statusUnchanged: "#A3BE8C", statusChanged: "#EBCB8B", statusError: "#BF616A",
      bgEmpty: "#20252E", bgInfoBar: "#2E3A4D",
      hlErrorFg: "#E5A4AA", hlErrorBg: "#412B32", hlInfoFg: "#88C0D0", hlInfoBg: "#273B47",
      hlWarnFg: "#EBCB8B", hlWarnBg: "#3C372B",
      statusErrorBg: "#412B32", statusErrorFg: "#E5A4AA",
      searchMatchBg: "#4E432C", searchMatchFg: "#EBCB8B",
      searchCurrentBg: "#5E81AC", searchCurrentFg: "#ECEFF4"
    },
    one_dark: {
      label: "One Dark", isDark: true,
      bgRoot: "#1B1F27", bgSurface: "#21252B", bgElevated: "#2C313A", bgEditor: "#282C34", bgGutter: "#21252B",
      fgPrimary: "#E6E9EF", fgMuted: "#9DA5B4", fgGutter: "#5C6370", accent: "#61AFEF", accentFg: "#21252B",
      border: "#3E4451", statusUnchanged: "#98C379", statusChanged: "#E5C07B", statusError: "#E06C75",
      bgEmpty: "#1B1F27", bgInfoBar: "#283140",
      hlErrorFg: "#E06C75", hlErrorBg: "#3B2327", hlInfoFg: "#56B6C2", hlInfoBg: "#1D3238",
      hlWarnFg: "#E5C07B", hlWarnBg: "#362F22",
      statusErrorBg: "#3B2327", statusErrorFg: "#E06C75",
      searchMatchBg: "#4A3D23", searchMatchFg: "#E5C07B",
      searchCurrentBg: "#61AFEF", searchCurrentFg: "#21252B"
    },
    gruvbox_dark: {
      label: "Gruvbox Dark", isDark: true,
      bgRoot: "#1D2021", bgSurface: "#282828", bgElevated: "#3C3836", bgEditor: "#242424", bgGutter: "#1D2021",
      fgPrimary: "#EBDBB2", fgMuted: "#A89984", fgGutter: "#7C6F64", accent: "#FE8019", accentFg: "#1D2021",
      border: "#504945", statusUnchanged: "#B8BB26", statusChanged: "#FABD2F", statusError: "#FB4934",
      bgEmpty: "#1D2021", bgInfoBar: "#32302F",
      hlErrorFg: "#FB4934", hlErrorBg: "#3C211E", hlInfoFg: "#83A598", hlInfoBg: "#223331",
      hlWarnFg: "#FABD2F", hlWarnBg: "#3B311E",
      statusErrorBg: "#3C211E", statusErrorFg: "#FB4934",
      searchMatchBg: "#54421E", searchMatchFg: "#FABD2F",
      searchCurrentBg: "#FE8019", searchCurrentFg: "#1D2021"
    }
  };

  const TAB_GROUPS = {
    Backend: "#7aa2f7",
    Workers: "#9ece6a"
  };

  const INITIAL_LOGS = {
    "app.log": {
      path: "C:\\logs\\app.log",
      encoding: "UTF-8",
      status: "unchanged",
      group: "Backend",
      lastError: "",
      lines: [
        "2026-12-16 11:45:01,102 [12] INFO  PulseTail.Startup - Application initialized successfully",
        "2026-12-16 11:45:01,245 [12] DEBUG ConfigLoader - Loaded user preferences from AppData",
        "2026-12-16 11:45:02,018 [14] INFO  SyncEngine - Starting template synchronization (21 files queued)",
        "2026-12-16 11:45:02,110 [14] DEBUG SyncEngine - filename: layout.json --- target: templates/default",
        "2026-12-16 11:45:02,389 [14] WARN  AssetClient - Slow response from upstream CDN (420 ms)",
        "2026-12-16 11:45:02,540 [14] INFO  SyncEngine - Synchronization completed: 21/21 files ready",
        "2026-12-16 11:45:03,005 [18] INFO  ApiGateway.Router - GET /v1/health -> 200 latency=4ms",
        "2026-12-16 11:45:03,041 [18] DEBUG NotifyService - WebSocket client connected: session=8af2379a",
        "2026-12-16 11:45:04,120 [21] ERROR ApiGateway.Proxy - Upstream timeout after 3000ms (status=503)",
        "2026-12-16 11:45:04,121 [21] ERROR WorkerPool - Retry 1/3 failed: endpoint unavailable",
        "2026-12-16 11:45:04,630 [21] INFO  WorkerPool - Retry 2/3 succeeded: connection restored latency=19ms",
        "2026-12-16 11:45:05,002 [25] INFO  OrderService - Order #A042 dispatched latency=14ms",
        "2026-12-16 11:45:06,109 [14] WARN  AuthService - Token expiring in 120 seconds, refreshing session",
        "2026-12-16 11:45:06,250 [14] INFO  AuthService - Session token renewed latency=9ms",
        "2026-12-16 11:45:07,012 [30] ERROR StorageAgent - Failed to archive rotated log batch: access denied",
        "2026-12-16 11:45:07,500 [12] INFO  TailWatcher - Tailing active, waiting for new entries..."
      ]
    },
    "auth-service.log": {
      path: "C:\\logs\\auth-service.log",
      encoding: "UTF-8",
      status: "changed",
      group: "Backend",
      lastError: "",
      lines: [
        "2026-12-16 13:40:12,002 [08] INFO  JwtKeys - Rotated signing key kid=k-2026-12",
        "2026-12-16 13:41:09,511 [08] INFO  OAuthLogin - User authenticated sub=usr_9081 latency=23ms",
        "2026-12-16 13:42:44,190 [11] WARN  RateLimit - Client 10.0.4.18 exceeded 60 req/min",
        "2026-12-16 13:44:03,877 [08] INFO  SessionStore - Cleaned 142 expired refresh tokens"
      ]
    },
    "worker-01.log": {
      path: "C:\\logs\\worker-01.log",
      encoding: "ANSI",
      status: "error",
      group: "Workers",
      lastError: "Access denied / rotation lock",
      lines: [
        "2026-12-16 13:44:50,110 [04] INFO  QueuePoll - Claimed batch size=25",
        "2026-12-16 13:44:52,400 [04] ERROR ReportRender - File lock timeout on C:\\spool\\inv_991.pdf",
        "2026-12-16 13:44:53,019 [04] ERROR QueueWorker - Dead-lettered task id=tsk_771 after 3 retries",
        "2026-12-16 13:44:55,880 [04] INFO  QueuePoll - Worker resumed cleanly latency=8ms"
      ]
    }
  };

  const STREAM_SAMPLES = [
    "[12] INFO  ApiGateway.Router - GET /v1/metrics -> 200 latency=6ms",
    "[14] WARN  TailWatcher - Log rotation detected, reopening file handle",
    "[21] ERROR ApiGateway.Proxy - Socket timeout reading upstream node-2 (status=503)",
    "[12] INFO  EventFlush - Flushed 128 buffered events latency=11ms"
  ];

  const I18N = {
    en: {
      siteModeLight: "Light Mode",
      siteModeDark: "Dark Mode",
      navShots: "Screenshots",
      navSim: "Simulator",
      navThemes: "Themes",
      navFeatures: "Features",
      navShortcuts: "Shortcuts & CLI",
      heroBadge: "Windows • Python & Tkinter • Standalone Executable",
      heroTitle: "Tail your logs in real time, fast and distraction-free.",
      heroSubtitle: "PulseTail pairs classic incremental tailing with multi-tab monitoring, instant Regex search and live filtering, custom highlight rules, and 9 built-in themes for Windows.",
      downloadPrefix: "Download PulseTail.exe",
      releaseNotesLink: "Release notes",
      latestReleaseLabel: "Latest GitHub Release:",
      trySimBtn: "Try Live Simulator",
      shotHeading: "Real Application Screenshots & Demos",
      shotSub: "Inspect the real desktop app in Tokyo Night, Light mode, or watch animated demos of Tab Groups, Ctrl+P Quick Switcher, and 9 themes.",
      btnShotDark: "Tokyo Night (Dark)",
      btnShotLight: "Light Theme (Regex)",
      btnShotGroups: "Tab Groups & Ctrl+P (GIF)",
      btnShotThemes: "Themes Showcase (GIF)",
      btnShotBoth: "Side by Side",
      capDark: "Tokyo Night Theme with Color-Coded Tab Groups & Live Filter",
      capLight: "Light Theme with Color-Coded Tab Groups & Regex Search",
      capGroups: "Animated Demo: Tab Groups Filtering & Ctrl+P Quick Switcher",
      capThemes: "Animated Demo: Switching Across PulseTail's Built-in Themes",
      simHeading: "Interactive Browser Simulator",
      simSub: "Faithful window replica: color-coded tab groups, top color bars, full-height gutter, Ctrl+P Quick Switcher, and Find/Filter bar.",
      themeLabel: "Theme:",
      injectLine: "+ Simulate Log",
      streamOff: "Auto-Stream: OFF",
      streamOn: "Auto-Stream: ON",
      toggleFind: "Find (Ctrl+F)",
      quickSwitchBtn: "Quick Switch (Ctrl+P)",
      addGroupBtn: "+ Group",
      ngTitle: "New Tab Group",
      ngPlaceholder: "Group name (e.g. Database)",
      ngAssignActive: "Assign active tab to this group",
      ngCancel: "Cancel",
      ngCreate: "Create Group",
      quickFilter: "Quick presets:",
      clearFilterPreset: "Clear filter",
      themesHeading: "9 Built-in Themes + Windows DWM Chrome",
      themesSub: "Click any palette below to preview it directly inside the simulator above.",
      featuresHeading: "Key Features",
      featuresSub: "Inspired by classic BareTail, refined for modern Windows workflows.",
      feat1Title: "Fast Incremental Tailing",
      feat1Body: "Monitors growing logs from byte offset (reading the last 512 KB on initial open), detects rotation/truncation, and enforces a configurable buffer cap (default 50,000 lines).",
      feat2Title: "Live Search & Filtering",
      feat2Body: "Find (Ctrl+F) or filter (Ctrl+Shift+F) with Case Sensitive (Aa) and Regex (.*) toggles while preserving original line numbers.",
      feat3Title: "Ordered Highlight Rules",
      feat3Body: "Custom foreground and background colors, Ignore Case, Invert Match, and live Regex validation with built-in ERROR and INFO defaults.",
      feat4Title: "Multi-Tab & Smooth Drag",
      feat4Body: "Per-tab status dots (unchanged, changed, error), flicker-free Chrome-style tab drag reordering, hover tooltips, middle-click close, and top/bottom strip placement.",
      feat5Title: "Color-Coded Tab Groups",
      feat5Body: "Organize logs into color-coded groups with tinted filter pills, top color bars on tabs, drag-to-group assignment, and Chrome-style group icons.",
      feat6Title: "Quick Switcher (Ctrl+P)",
      feat6Body: "Jump to any open log instantly by filename, full path, or group name using Ctrl+P, plus Ctrl+Tab and Ctrl+1–9 shortcuts.",
      feat7Title: "Native Windows Integration",
      feat7Body: "Native WM_DROPFILES drag-and-drop, CF_HDROP real-file clipboard copy, always-on-top, and vertical window tiling presets.",
      feat8Title: "Encoding & Preferences",
      feat8Body: "Per-tab UTF-8 (with cp1252 fallback), ANSI, and ASCII decoding, plus JSON or Windows Registry preferences persistence.",
      feat9Title: "In-App Auto-Updater",
      feat9Body: "Checks GitHub Releases on startup or on demand, downloads the new PulseTail.exe, and relaunches cleanly on Windows.",
      shortcutsHeading: "Essential Shortcuts",
      colKey: "Shortcut",
      colAction: "Action",
      cliHeading: "Command-Line Interface (CLI)",
      cliSub: "Open multiple logs, load custom configs, or tile instances vertically at startup.",
      footerLeft: "PulseTail — Open-source Python & Tkinter log viewer for Windows.",
      footerRepo: "GitHub Repository",
      copyBtn: "Copy",
      copiedBtn: "Copied!",
      shortcuts: [
        ["Ctrl+O", "Open log file(s)"],
        ["Ctrl+W / Middle-click", "Close active or clicked tab"],
        ["Ctrl+P", "Open Quick Tab Switcher (search by name, path, or group)"],
        ["Ctrl+Tab / Ctrl+Shift+Tab", "Switch to next / previous tab"],
        ["Ctrl+Shift+Left / Right", "Move active tab left / right"],
        ["Ctrl+1 – Ctrl+9", "Jump to tab 1–9"],
        ["Ctrl+F / Ctrl+Shift+F", "Open Find / Filter bar"],
        ["F3 / Shift+F3", "Jump to next / previous match"],
        ["Ctrl+L / F5", "Clear view / Reload file"],
        ["Alt+M", "Show or hide main menu"]
      ],
      cliItems: [
        { desc: "Open one or more log files on startup", cmd: ".\\PulseTail.exe C:\\logs\\app.log C:\\logs\\error.log" },
        { desc: "Load a custom JSON preferences file", cmd: ".\\PulseTail.exe --config .\\custom-prefs.json C:\\logs\\app.log" },
        { desc: "Tile two instances vertically", cmd: ".\\PulseTail.exe --tile-window-count 2 --tile-window-index 0 C:\\logs\\app.log" },
        { desc: "Set explicit window geometry and state", cmd: ".\\PulseTail.exe --window-position 100,100,1200,800 --window-state normal C:\\logs\\app.log" }
      ]
    },
    pt: {
      siteModeLight: "Modo Claro",
      siteModeDark: "Modo Escuro",
      navShots: "Capturas",
      navSim: "Simulador",
      navThemes: "Temas",
      navFeatures: "Funcionalidades",
      navShortcuts: "Atalhos & CLI",
      heroBadge: "Windows • Python & Tkinter • Executável Standalone",
      heroTitle: "Monitoriza os teus logs em tempo real, com leveza e precisão.",
      heroSubtitle: "O PulseTail combina a rapidez do tailing incremental com múltiplos separadores, pesquisa e filtro Regex em direto, realce por regras personalizadas e 9 temas integrados para Windows.",
      downloadPrefix: "Transferir PulseTail.exe",
      releaseNotesLink: "Notas de lançamento",
      latestReleaseLabel: "Último Release no GitHub:",
      trySimBtn: "Testar Simulador",
      shotHeading: "Capturas Reais & Animações",
      shotSub: "Explora a aplicação real em Tokyo Night, modo Claro, ou vê as demonstrações animadas dos Grupos de Separadores, Ctrl+P e dos 9 temas.",
      btnShotDark: "Tokyo Night (Escuro)",
      btnShotLight: "Tema Claro (Regex)",
      btnShotGroups: "Grupos & Ctrl+P (GIF)",
      btnShotThemes: "Temas em Direto (GIF)",
      btnShotBoth: "Lado a Lado",
      capDark: "Tema Tokyo Night com Grupos Coloridos e Filtro em Tempo Real",
      capLight: "Tema Claro com Grupos Coloridos e Pesquisa Regex",
      capGroups: "Demo Animada: Filtragem por Grupos e Quick Switcher (Ctrl+P)",
      capThemes: "Demo Animada: Alternância entre os Temas do PulseTail",
      simHeading: "Simulador Interativo no Browser",
      simSub: "Réplica fiel da janela: grupos coloridos com barra no topo dos separadores, gutter a toda a altura, Quick Switcher (Ctrl+P) e barra Find/Filter.",
      themeLabel: "Tema:",
      injectLine: "+ Simular Log",
      streamOff: "Auto-Stream: OFF",
      streamOn: "Auto-Stream: ON",
      toggleFind: "Find (Ctrl+F)",
      quickSwitchBtn: "Troca Rápida (Ctrl+P)",
      addGroupBtn: "+ Grupo",
      ngTitle: "Novo Grupo de Separadores",
      ngPlaceholder: "Nome do grupo (ex: Base de Dados)",
      ngAssignActive: "Associar separador ativo a este grupo",
      ngCancel: "Cancelar",
      ngCreate: "Criar Grupo",
      quickFilter: "Filtros rápidos:",
      clearFilterPreset: "Limpar filtro",
      themesHeading: "9 Temas Integrados + Barra Windows DWM",
      themesSub: "Clica em qualquer paleta abaixo para a pré-visualizar diretamente no simulador acima.",
      featuresHeading: "Funcionalidades Principais",
      featuresSub: "Inspirado no BareTail clássico, modernizado para fluxos de trabalho atuais no Windows.",
      feat1Title: "Leitura Incremental Rápida",
      feat1Body: "Monitoriza ficheiros a partir do offset de bytes (lendo os últimos 512 KB na abertura inicial), deteta truncagem/rotação e aplica limite configurável (por omissão 50.000 linhas).",
      feat2Title: "Pesquisa & Filtro em Direto",
      feat2Body: "Localiza (Ctrl+F) ou filtra (Ctrl+Shift+F) com suporte a maiúsculas/minúsculas (Aa) e Regex (.*), preservando os números de linha originais.",
      feat3Title: "Realce por Regras Personalizadas",
      feat3Body: "Cores personalizadas de texto e fundo, Ignore Case, Invert Match e validação de expressões regulares com regras predefinidas para ERROR e INFO.",
      feat4Title: "Separadores & Arrasto Suave",
      feat4Body: "Indicadores de estado por separador (unchanged, changed, error), reordenação suave estilo Chrome sem cintilação, tooltips e fecho com botão do meio.",
      feat5Title: "Grupos de Separadores Coloridos",
      feat5Body: "Organiza logs em grupos com código de cores, pills de filtro tonalizadas, barra colorida no topo dos separadores, drag-to-group e ícone estilo Chrome.",
      feat6Title: "Quick Switcher (Ctrl+P)",
      feat6Body: "Salta instantaneamente para qualquer log aberto por nome, caminho ou grupo com Ctrl+P, além de Ctrl+Tab e Ctrl+1–9.",
      feat7Title: "Integração Nativa Windows",
      feat7Body: "Arrastar-e-largar nativo (WM_DROPFILES), copiar o ficheiro real para o Explorador (CF_HDROP), always-on-top e predefinições de mosaico vertical.",
      feat8Title: "Codificação & Preferências",
      feat8Body: "Suporte para UTF-8 (fallback cp1252), ANSI e ASCII por separador, com persistência em JSON ou no Registo do Windows.",
      feat9Title: "Auto-Updater Integrado",
      feat9Body: "Verifica lançamentos no GitHub Releases no arranque ou a pedido, transfere o novo PulseTail.exe e reinicia automaticamente no Windows.",
      shortcutsHeading: "Atalhos Essenciais",
      colKey: "Atalho",
      colAction: "Ação",
      cliHeading: "Linha de Comandos (CLI)",
      cliSub: "Abre vários logs, carrega configurações ou organiza janelas em mosaico vertical no arranque.",
      footerLeft: "PulseTail — Código aberto em Python & Tkinter para Windows.",
      footerRepo: "Repositório GitHub",
      copyBtn: "Copiar",
      copiedBtn: "Copiado!",
      shortcuts: [
        ["Ctrl+O", "Abrir ficheiro(s) de log"],
        ["Ctrl+W / Botão do meio", "Fechar separador ativo ou clicado"],
        ["Ctrl+P", "Abrir Quick Switcher (pesquisar por nome, caminho ou grupo)"],
        ["Ctrl+Tab / Ctrl+Shift+Tab", "Alternar para separador seguinte / anterior"],
        ["Ctrl+Shift+Left / Right", "Mover separador ativo para a esquerda / direita"],
        ["Ctrl+1 – Ctrl+9", "Saltar para separador 1–9"],
        ["Ctrl+F / Ctrl+Shift+F", "Abrir barra de pesquisa / filtragem"],
        ["F3 / Shift+F3", "Ocorrência seguinte / anterior"],
        ["Ctrl+L / F5", "Limpar vista (Clear View) / Recarregar"],
        ["Alt+M", "Mostrar ou ocultar o menu principal"]
      ],
      cliItems: [
        { desc: "Abrir um ou mais ficheiros no arranque", cmd: ".\\PulseTail.exe C:\\logs\\app.log C:\\logs\\error.log" },
        { desc: "Carregar preferências JSON personalizadas", cmd: ".\\PulseTail.exe --config .\\custom-prefs.json C:\\logs\\app.log" },
        { desc: "Organizar duas janelas em mosaico vertical", cmd: ".\\PulseTail.exe --tile-window-count 2 --tile-window-index 0 C:\\logs\\app.log" },
        { desc: "Definir geometria e estado inicial da janela", cmd: ".\\PulseTail.exe --window-position 100,100,1200,800 --window-state normal C:\\logs\\app.log" }
      ]
    }
  };

  function resolveInitialLang() {
    const params = new URLSearchParams(window.location.search);
    const qLang = (params.get("lang") || "").toLowerCase();
    if (qLang === "pt" || qLang === "pt-pt") return "pt";
    if (qLang === "en") return "en";
    try {
      const saved = localStorage.getItem("pulsetail_site_lang");
      if (saved === "pt" || saved === "en") return saved;
    } catch (_) {}
    return "en";
  }

  function resolveInitialSiteTheme() {
    try {
      const saved = localStorage.getItem("pulsetail_site_theme");
      if (saved === "light" || saved === "dark") return saved;
    } catch (_) {}
    return "dark";
  }

  const state = {
    lang: resolveInitialLang(),
    siteTheme: resolveInitialSiteTheme(),
    shotMode: "dark",
    latestVersion: DEFAULT_VERSION,
    releasePageUrl: RELEASES_FALLBACK_URL,
    downloadUrl: RELEASES_FALLBACK_URL,
    releaseDate: "",
    themeKey: "tokyo_night",
    menuHidden: false,
    openMenu: null,
    tabPosition: "top",
    activeGroupFilter: "",
    activeTab: "app.log",
    followTail: true,
    autoStream: false,
    searchOpen: true,
    caseSensitive: false,
    useRegex: true,
    filterMode: false,
    query: "",
    currentMatchIdx: -1,
    rules: { error: true, info: true, warn: true },
    streamIndex: 0,
    logs: JSON.parse(JSON.stringify(INITIAL_LOGS))
  };

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function applySiteTheme() {
    document.documentElement.setAttribute("data-theme", state.siteTheme);
    const btn = document.getElementById("toggle-site-mode");
    const dict = I18N[state.lang];
    btn.textContent = state.siteTheme === "dark" ? dict.siteModeLight : dict.siteModeDark;
  }

  function renderReleaseInfo() {
    const dict = I18N[state.lang];
    document.getElementById("header-version").textContent = state.latestVersion;
    document.getElementById("download-btn").href = state.downloadUrl;
    document.getElementById("download-btn-label").textContent = `${dict.downloadPrefix} (${state.latestVersion})`;

    const metaEl = document.getElementById("release-meta");
    const dateSuffix = state.releaseDate ? ` • ${escapeHtml(state.releaseDate)}` : "";
    metaEl.innerHTML = `${escapeHtml(dict.latestReleaseLabel)} <span class="mono">${escapeHtml(state.latestVersion)}</span>${dateSuffix} · <a href="${escapeHtml(state.releasePageUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(dict.releaseNotesLink)}</a>`;
  }

  async function fetchLatestRelease() {
    try {
      const resp = await fetch(RELEASES_API_URL, {
        headers: { Accept: "application/vnd.github+json" }
      });
      if (!resp.ok) return;
      const payload = await resp.json();
      if (payload && payload.tag_name) {
        state.latestVersion = String(payload.tag_name).trim();
      }
      if (payload && payload.html_url) {
        state.releasePageUrl = String(payload.html_url);
      }
      if (payload && payload.published_at) {
        state.releaseDate = String(payload.published_at).slice(0, 10);
      }
      const assets = Array.isArray(payload && payload.assets) ? payload.assets : [];
      const exeAsset = assets.find(
        (a) => a && typeof a.name === "string" && a.name.toLowerCase().endsWith(".exe") && a.browser_download_url
      );
      if (exeAsset) {
        state.downloadUrl = String(exeAsset.browser_download_url);
      } else if (payload && payload.html_url) {
        state.downloadUrl = String(payload.html_url);
      }
      renderReleaseInfo();
    } catch (_) {
      // Keep fallback link silently if offline or rate-limited.
    }
  }

  function renderScreenshots() {
    const dict = I18N[state.lang];
    const singleCard = document.getElementById("single-shot-card");
    const bothGrid = document.getElementById("both-shot-grid");
    const img = document.getElementById("single-shot-img");
    const caption = document.getElementById("single-shot-caption");
    const source = document.getElementById("single-shot-source");

    ["dark", "light", "groups", "themes", "both"].forEach((mode) => {
      const btn = document.getElementById(`shot-${mode}`);
      if (btn) btn.classList.toggle("active", state.shotMode === mode);
    });

    if (state.shotMode === "both") {
      singleCard.classList.add("hidden");
      bothGrid.classList.add("visible");
    } else {
      bothGrid.classList.remove("visible");
      singleCard.classList.remove("hidden");
      if (state.shotMode === "dark") {
        img.src = "./assets/preview-dark.png";
        caption.textContent = dict.capDark;
        source.textContent = "docs/preview-dark.png";
      } else if (state.shotMode === "light") {
        img.src = "./assets/preview.png";
        caption.textContent = dict.capLight;
        source.textContent = "docs/preview.png";
      } else if (state.shotMode === "groups") {
        img.src = "./assets/demo-groups.gif";
        caption.textContent = dict.capGroups;
        source.textContent = "docs/demo-groups.gif";
      } else {
        img.src = "./assets/demo-themes.gif";
        caption.textContent = dict.capThemes;
        source.textContent = "docs/demo-themes.gif";
      }
    }
  }

  function renderThemeSwatches() {
    const container = document.getElementById("theme-swatches");
    container.innerHTML = Object.entries(THEMES).map(([key, t]) => `
      <button type="button" class="swatch-card" data-theme-pick="${escapeHtml(key)}">
        <div class="swatch-left">
          <div class="swatch-box" style="border-color:${t.border};background:${t.bgEditor};">
            <div class="swatch-top" style="background:${t.bgSurface};border-color:${t.border};"></div>
            <div class="swatch-dots">
              <span style="background:${t.accent};"></span>
              <span style="background:${t.hlInfoFg};"></span>
              <span style="background:${t.hlErrorFg};"></span>
            </div>
          </div>
          <div>
            <div class="swatch-name">${escapeHtml(t.label)}</div>
            <div class="swatch-meta mono">${escapeHtml(t.bgEditor)} • ${escapeHtml(t.accent)}</div>
          </div>
        </div>
        <span class="badge-tag">${t.isDark ? "Dark" : "Light"}</span>
      </button>
    `).join("");

    container.querySelectorAll("[data-theme-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const picked = btn.getAttribute("data-theme-pick");
        if (THEMES[picked]) {
          state.themeKey = picked;
          document.getElementById("sim-theme-select").value = picked;
          renderApp();
          document.getElementById("simulator").scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    });
  }

  function buildMatcher() {
    const q = state.query;
    if (!q) return { regex: null, error: false };
    const flags = state.caseSensitive ? "g" : "gi";
    try {
      const pattern = state.useRegex ? q : escapeRegex(q);
      return { regex: new RegExp(pattern, flags), error: false };
    } catch (_) {
      return { regex: null, error: true };
    }
  }

  function getLineMatches(line, regex) {
    if (!regex) return [];
    regex.lastIndex = 0;
    const spans = [];
    let match;
    let guard = 0;
    while ((match = regex.exec(line)) !== null && guard < 200) {
      guard += 1;
      if (match[0].length === 0) {
        regex.lastIndex += 1;
        continue;
      }
      spans.push({ start: match.index, end: match.index + match[0].length });
    }
    return spans;
  }

  function renderHighlightedLine(line, spans, globalStartOffset, currentMatchIdx, theme) {
    if (!spans.length) return escapeHtml(line);
    let out = "";
    let cursor = 0;
    spans.forEach((sp, localIdx) => {
      const globalIdx = globalStartOffset + localIdx;
      if (sp.start > cursor) out += escapeHtml(line.slice(cursor, sp.start));
      const isCurrent = globalIdx === currentMatchIdx;
      const bg = isCurrent ? theme.searchCurrentBg : theme.searchMatchBg;
      const fg = isCurrent ? theme.searchCurrentFg : theme.searchMatchFg;
      out += `<mark style="background:${bg};color:${fg};padding:0;">${escapeHtml(line.slice(sp.start, sp.end))}</mark>`;
      cursor = sp.end;
    });
    if (cursor < line.length) out += escapeHtml(line.slice(cursor));
    return out;
  }

  function getTextHighlightColors(line, theme) {
    const lower = line.toLowerCase();
    if (state.rules.error && lower.includes("error")) {
      return { bg: theme.hlErrorBg, fg: theme.hlErrorFg };
    }
    if (state.rules.info && lower.includes("info")) {
      return { bg: theme.hlInfoBg, fg: theme.hlInfoFg };
    }
    if (state.rules.warn && (lower.includes(" warn ") || lower.includes(" debug "))) {
      return { bg: theme.hlWarnBg, fg: theme.hlWarnFg };
    }
    return null;
  }

  function syncScrollbars() {
    const textCol = document.getElementById("text-col");
    const gutterCol = document.getElementById("gutter-col");
    gutterCol.scrollTop = textCol.scrollTop;

    const vsWell = document.getElementById("vs-well");
    const vsThumb = document.getElementById("vs-thumb");
    const vMax = Math.max(0, textCol.scrollHeight - textCol.clientHeight);
    if (vMax <= 1) {
      vsThumb.style.top = "2px";
      vsThumb.style.height = `${Math.max(24, vsWell.clientHeight - 4)}px`;
    } else {
      const ratio = textCol.clientHeight / textCol.scrollHeight;
      const thumbH = Math.max(24, Math.floor(vsWell.clientHeight * ratio));
      const travel = Math.max(1, vsWell.clientHeight - thumbH);
      const top = Math.round((textCol.scrollTop / vMax) * travel);
      vsThumb.style.top = `${top}px`;
      vsThumb.style.height = `${thumbH}px`;
    }

    const hsWell = document.getElementById("hs-well");
    const hsThumb = document.getElementById("hs-thumb");
    const hMax = Math.max(0, textCol.scrollWidth - textCol.clientWidth);
    if (hMax <= 1) {
      hsThumb.style.left = "2px";
      hsThumb.style.width = `${Math.max(32, hsWell.clientWidth - 4)}px`;
    } else {
      const ratio = textCol.clientWidth / textCol.scrollWidth;
      const thumbW = Math.max(32, Math.floor(hsWell.clientWidth * ratio));
      const travel = Math.max(1, hsWell.clientWidth - thumbW);
      const left = Math.round((textCol.scrollLeft / hMax) * travel);
      hsThumb.style.left = `${left}px`;
      hsThumb.style.width = `${thumbW}px`;
    }
  }

  function applyAppChrome() {
    const t = THEMES[state.themeKey];
    const isLight = state.themeKey === "light";
    const win = document.getElementById("app-window");
    win.style.borderColor = t.border;
    win.style.backgroundColor = t.bgRoot;
    win.style.color = t.fgPrimary;

    const titlebar = document.getElementById("app-titlebar");
    titlebar.style.backgroundColor = isLight ? "#FFFFFF" : t.bgRoot;
    titlebar.style.color = t.fgPrimary;

    const menubar = document.getElementById("app-menubar");
    const showMenuBtn = document.getElementById("sim-show-menu");
    if (state.menuHidden) {
      menubar.classList.add("hidden");
      showMenuBtn.classList.remove("hidden");
    } else {
      menubar.classList.remove("hidden");
      showMenuBtn.classList.add("hidden");
      const menuBg = isLight ? "#FFFFFF" : t.bgRoot;
      menubar.style.backgroundColor = menuBg;
      menubar.style.borderBottom = isLight ? "1px solid #E5E5E5" : `1px solid ${t.border}`;
      menubar.style.color = t.fgPrimary;
      menubar.querySelectorAll(".menu-btn").forEach((btn) => {
        const isOpen = state.openMenu === btn.getAttribute("data-menu");
        btn.style.backgroundColor = isOpen ? t.bgElevated : menuBg;
        btn.style.color = t.fgPrimary;
      });
    }

    const dropdown = document.getElementById("menubar-dropdown");
    dropdown.style.backgroundColor = t.bgSurface;
    dropdown.style.borderColor = t.border;
    dropdown.style.color = t.fgPrimary;

    const toolbar = document.getElementById("app-toolbar");
    toolbar.style.backgroundColor = t.bgSurface;
    toolbar.style.borderColor = t.border;
    toolbar.style.color = t.fgPrimary;
    toolbar.querySelectorAll(".tb-btn").forEach((btn) => {
      btn.style.backgroundColor = isLight ? "#FDFDFD" : t.bgElevated;
      btn.style.borderColor = isLight ? "#ADADAD" : t.border;
      btn.style.borderRadius = isLight ? "2px" : "0px";
      btn.style.color = t.fgPrimary;
    });

    const followChk = document.getElementById("tb-follow-chk");
    followChk.checked = state.followTail;
    followChk.style.accentColor = t.accent;

    const encSel = document.getElementById("tb-encoding");
    encSel.style.backgroundColor = isLight ? "#FFFFFF" : t.bgEditor;
    encSel.style.borderColor = isLight ? "#ADADAD" : t.border;
    encSel.style.borderRadius = isLight ? "2px" : "0px";
    encSel.style.color = t.fgPrimary;

    const hlPop = document.getElementById("hl-popover");
    hlPop.style.backgroundColor = t.bgSurface;
    hlPop.style.borderColor = t.border;
    hlPop.style.color = t.fgPrimary;

    const workspace = document.getElementById("app-workspace");
    const tabStrip = document.getElementById("app-tabs");
    const contentArea = document.getElementById("app-content-area");
    tabStrip.style.backgroundColor = t.bgSurface;
    if (state.tabPosition === "bottom") {
      workspace.appendChild(contentArea);
      workspace.appendChild(tabStrip);
    } else {
      workspace.appendChild(tabStrip);
      workspace.appendChild(contentArea);
    }

    const vTrack = document.getElementById("v-scroll-track");
    const hTrack = document.getElementById("h-scroll-track");
    const corner = document.getElementById("scroll-corner");
    const vsThumb = document.getElementById("vs-thumb");
    const hsThumb = document.getElementById("hs-thumb");

    const troughBg = isLight ? "#F0F0F0" : t.bgRoot;
    const thumbBg = isLight ? "#CDCDCD" : t.border;
    const trackBorder = isLight ? "#E2E2E2" : t.bgRoot;
    const arrowCol = isLight ? "#606060" : t.fgMuted;

    vTrack.style.backgroundColor = troughBg;
    vTrack.style.borderColor = trackBorder;
    vTrack.style.color = arrowCol;
    hTrack.style.backgroundColor = troughBg;
    hTrack.style.borderColor = trackBorder;
    hTrack.style.color = arrowCol;
    corner.style.backgroundColor = troughBg;
    corner.style.borderColor = trackBorder;
    vsThumb.style.backgroundColor = thumbBg;
    hsThumb.style.backgroundColor = thumbBg;

    const searchbar = document.getElementById("app-searchbar");
    if (state.searchOpen) {
      searchbar.classList.remove("hidden");
      searchbar.style.backgroundColor = t.bgSurface;
      searchbar.style.borderColor = t.border;
      searchbar.style.color = t.fgPrimary;
      const inp = document.getElementById("search-input");
      inp.style.backgroundColor = t.bgEditor;
      inp.style.borderColor = t.border;
      inp.style.color = t.fgPrimary;
      searchbar.querySelectorAll(".sb-btn").forEach((btn) => {
        btn.style.backgroundColor = isLight ? "#FDFDFD" : t.bgElevated;
        btn.style.borderColor = isLight ? "#ADADAD" : t.border;
        btn.style.color = t.fgPrimary;
      });
      ["opt-case", "opt-regex", "opt-filter"].forEach((id) => {
        document.getElementById(id).style.accentColor = t.accent;
      });
    } else {
      searchbar.classList.add("hidden");
    }
  }

  function renderGroupStrip() {
    const t = THEMES[state.themeKey];
    const strip = document.getElementById("app-group-strip");
    if (!strip) return;
    strip.innerHTML = "";
    strip.style.backgroundColor = t.bgSurface;
    const allNames = Object.keys(state.logs);
    if (allNames.length === 0) {
      strip.classList.add("hidden");
      return;
    }
    strip.classList.remove("hidden");

    const makePill = (label, count, groupKey, dotColor) => {
      const active = state.activeGroupFilter === groupKey;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "group-pill";
      btn.style.backgroundColor = active ? t.bgElevated : "transparent";
      btn.style.borderColor = active ? (dotColor || t.accent) : t.border;
      btn.style.color = active ? t.fgPrimary : t.fgMuted;
      btn.style.fontWeight = active ? "600" : "400";
      if (dotColor) {
        const d = document.createElement("span");
        d.className = "group-dot";
        d.style.backgroundColor = dotColor;
        btn.appendChild(d);
      }
      const txt = document.createElement("span");
      txt.textContent = `${label} (${count})`;
      btn.appendChild(txt);
      btn.addEventListener("click", () => {
        state.activeGroupFilter = groupKey;
        const visible = Object.keys(state.logs).filter((n) => !groupKey || state.logs[n].group === groupKey);
        if (visible.length && !visible.includes(state.activeTab)) {
          state.activeTab = visible[0];
        }
        renderApp();
      });
      return btn;
    };

    strip.appendChild(makePill("All", allNames.length, "", null));
    Object.entries(TAB_GROUPS).forEach(([gName, gColor]) => {
      const count = allNames.filter((n) => state.logs[n].group === gName).length;
      const gPill = makePill(gName, count, gName, gColor);
      gPill.addEventListener("dragover", (e) => {
        e.preventDefault();
        gPill.style.borderColor = gColor;
      });
      gPill.addEventListener("drop", (e) => {
        e.preventDefault();
        const tabName = e.dataTransfer ? e.dataTransfer.getData("text/plain") : "";
        if (tabName && state.logs[tabName]) {
          state.logs[tabName].group = gName;
          renderApp();
        }
      });
      strip.appendChild(gPill);
    });

    const addBtn = document.createElement("button");
    addBtn.type = "button";
    addBtn.className = "group-add-btn";
    addBtn.style.color = t.fgMuted;
    addBtn.textContent = I18N[state.lang].addGroupBtn || "+ Group";
    addBtn.addEventListener("click", openNewGroupModal);
    strip.appendChild(addBtn);
  }

  function renderTabs() {
    const t = THEMES[state.themeKey];
    const container = document.getElementById("app-tabs");
    container.innerHTML = "";
    const allNames = Object.keys(state.logs);
    const names = state.activeGroupFilter
      ? allNames.filter((n) => state.logs[n].group === state.activeGroupFilter)
      : allNames;
    if (names.length === 0) {
      container.classList.add("hidden");
      return;
    }
    container.classList.remove("hidden");

    names.forEach((name) => {
      const tabInfo = state.logs[name];
      const isActive = name === state.activeTab;
      const statusColor = tabInfo.status === "error"
        ? t.statusError
        : tabInfo.status === "changed"
        ? t.statusChanged
        : t.statusUnchanged;
      const groupColor = tabInfo.group ? TAB_GROUPS[tabInfo.group] : null;
      const tabBorder = isActive && state.themeKey !== "light" ? t.accent : t.border;
      const tabBg = isActive ? t.bgElevated : t.bgSurface;

      const pill = document.createElement("div");
      pill.className = "tab-pill";
      pill.draggable = true;
      pill.addEventListener("dragstart", (e) => {
        if (e.dataTransfer) e.dataTransfer.setData("text/plain", name);
      });
      pill.style.backgroundColor = tabBg;
      pill.style.borderColor = tabBorder;
      pill.style.color = isActive ? t.fgPrimary : t.fgMuted;
      pill.style.fontWeight = isActive ? "600" : "400";

      if (groupColor) {
        const bar = document.createElement("span");
        bar.className = "tab-group-bar";
        bar.style.backgroundColor = groupColor;
        pill.appendChild(bar);
      }

      const dot = document.createElement("span");
      dot.textContent = "●";
      dot.style.color = statusColor;

      const lbl = document.createElement("span");
      lbl.textContent = name;

      const closeTab = () => {
        delete state.logs[name];
        const remaining = Object.keys(state.logs);
        state.activeTab = remaining.length ? remaining[0] : null;
        renderApp();
      };

      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.textContent = "×";
      closeBtn.className = "tab-close";
      closeBtn.style.color = t.fgMuted;
      closeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        closeTab();
      });

      pill.addEventListener("auxclick", (e) => {
        if (e.button === 1) {
          e.preventDefault();
          closeTab();
        }
      });

      pill.appendChild(dot);
      pill.appendChild(lbl);
      pill.appendChild(closeBtn);
      pill.addEventListener("click", () => {
        state.activeTab = name;
        state.currentMatchIdx = 0;
        renderApp();
      });
      container.appendChild(pill);
    });
  }

  function renderEditorAndInfoBar() {
    const t = THEMES[state.themeKey];
    const gutterCol = document.getElementById("gutter-col");
    const textCol = document.getElementById("text-col");
    const infoBar = document.getElementById("tb-info-bar");
    const matchStatus = document.getElementById("match-status");
    const encSel = document.getElementById("tb-encoding");

    if (!state.activeTab || !state.logs[state.activeTab]) {
      gutterCol.style.backgroundColor = t.bgEmpty;
      textCol.style.backgroundColor = t.bgEmpty;
      gutterCol.innerHTML = "";
      textCol.innerHTML = "";
      infoBar.textContent = "Select a log file to view...";
      infoBar.style.backgroundColor = t.bgInfoBar;
      infoBar.style.color = t.fgPrimary;
      infoBar.style.borderColor = t.border;
      matchStatus.textContent = "";
      syncScrollbars();
      return;
    }

    const logObj = state.logs[state.activeTab];
    encSel.value = logObj.encoding;
    gutterCol.style.backgroundColor = t.bgGutter;
    gutterCol.style.color = t.fgGutter;
    textCol.style.backgroundColor = t.bgEditor;

    const { regex, error } = buildMatcher();
    const totalLines = logObj.lines.length;
    const visibleRows = [];
    let totalMatches = 0;

    logObj.lines.forEach((line, idx) => {
      const lineNum = idx + 1;
      const spans = regex ? getLineMatches(line, regex) : [];
      if (state.filterMode && regex && spans.length === 0) return;
      visibleRows.push({ lineNum, line, spans, globalOffset: totalMatches });
      totalMatches += spans.length;
    });

    if (totalMatches === 0) {
      state.currentMatchIdx = -1;
    } else if (state.currentMatchIdx < 0 || state.currentMatchIdx >= totalMatches) {
      state.currentMatchIdx = 0;
    }

    if (error) {
      matchStatus.textContent = "Invalid regex";
      matchStatus.style.color = t.statusError;
    } else if (!state.query) {
      matchStatus.textContent = "";
    } else if (state.filterMode) {
      matchStatus.textContent = `${visibleRows.length} lines`;
      matchStatus.style.color = t.fgMuted;
    } else if (totalMatches > 0) {
      matchStatus.textContent = `${state.currentMatchIdx + 1} / ${totalMatches}`;
      matchStatus.style.color = t.fgMuted;
    } else {
      matchStatus.textContent = "0 / 0";
      matchStatus.style.color = t.fgMuted;
    }

    const byteSize = logObj.lines.join("\n").length;
    if (logObj.status === "error") {
      infoBar.textContent = `${logObj.path}  (ERROR: ${logObj.lastError})`;
      infoBar.style.backgroundColor = t.statusErrorBg;
      infoBar.style.color = t.statusErrorFg;
    } else {
      let infoText = `${logObj.path}  —  ${visibleRows.length} lines, ${byteSize.toLocaleString("en-US")} B`;
      if (state.filterMode && state.query && !error) {
        infoText += `  [Filtered: ${visibleRows.length}/${totalLines}]`;
      }
      infoBar.textContent = infoText;
      infoBar.style.backgroundColor = state.themeKey === "light" ? t.bgElevated : t.bgEditor;
      infoBar.style.color = t.fgPrimary;
    }
    infoBar.style.borderColor = t.border;

    gutterCol.innerHTML = visibleRows.map((row) => `<div>${row.lineNum}</div>`).join("");
    textCol.innerHTML = visibleRows.map((row) => {
      const hl = getTextHighlightColors(row.line, t);
      const textStyle = hl ? `background:${hl.bg};color:${hl.fg};` : `color:${t.fgPrimary};`;
      const rendered = renderHighlightedLine(row.line, row.spans, row.globalOffset, state.currentMatchIdx, t);
      return `<div class="log-line"><span style="${textStyle}">${rendered}</span></div>`;
    }).join("");

    if (state.followTail && visibleRows.length > 16) {
      textCol.scrollTop = textCol.scrollHeight;
    }
    requestAnimationFrame(syncScrollbars);
  }

  function renderMenuDropdown() {
    const dropdown = document.getElementById("menubar-dropdown");
    if (!state.openMenu) {
      dropdown.classList.add("hidden");
      return;
    }
    const t = THEMES[state.themeKey];
    const menus = {
      file: [
        { label: "Open... (Ctrl+O)", action: restoreAllTabs },
        { label: "Close Tab (Ctrl+W)", action: closeCurrentTab },
        { label: "Restore Sample Tabs", action: restoreAllTabs }
      ],
      edit: [
        { label: "Find... (Ctrl+F)", action: () => openSearchBar(false) },
        { label: "Filter... (Ctrl+Shift+F)", action: () => openSearchBar(true) },
        { label: "Find Next (F3)", action: () => stepMatch(1) },
        { label: "Clear View (Ctrl+L)", action: clearActiveView }
      ],
      view: [
        { label: `${state.followTail ? "✓ " : ""}Follow Tail`, action: () => { state.followTail = !state.followTail; } },
        { label: "Reload (F5)", action: reloadActiveTab },
        { label: state.tabPosition === "top" ? "Move Tabs to Bottom" : "Move Tabs to Top", action: () => { state.tabPosition = state.tabPosition === "top" ? "bottom" : "top"; } },
        { label: "Hide Main Menu (Alt+M)", action: () => { state.menuHidden = true; } }
      ],
      preferences: [
        { label: "Highlighting...", action: () => { document.getElementById("hl-popover").classList.toggle("hidden"); } },
        { label: "Theme: Next Theme", action: cycleTheme }
      ],
      help: [
        { label: `PulseTail ${state.latestVersion} (GitHub)`, action: () => { window.open(`https://github.com/${REPO_OWNER}/${REPO_NAME}`, "_blank", "noopener"); } }
      ]
    };

    const items = menus[state.openMenu] || [];
    dropdown.innerHTML = "";
    items.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.style.color = t.fgPrimary;
      btn.textContent = item.label;
      btn.addEventListener("mouseenter", () => { btn.style.backgroundColor = t.accent; btn.style.color = t.accentFg; });
      btn.addEventListener("mouseleave", () => { btn.style.backgroundColor = "transparent"; btn.style.color = t.fgPrimary; });
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        state.openMenu = null;
        item.action();
        renderApp();
      });
      dropdown.appendChild(btn);
    });
    dropdown.classList.remove("hidden");
  }

  function renderApp() {
    document.getElementById("opt-case").checked = state.caseSensitive;
    document.getElementById("opt-regex").checked = state.useRegex;
    document.getElementById("opt-filter").checked = state.filterMode;
    applyAppChrome();
    renderGroupStrip();
    renderTabs();
    renderEditorAndInfoBar();
    renderMenuDropdown();
  }

  function renderStaticContent() {
    const dict = I18N[state.lang];
    document.documentElement.lang = state.lang === "pt" ? "pt-PT" : "en";

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });

    document.getElementById("sim-stream-btn").textContent = state.autoStream ? dict.streamOn : dict.streamOff;

    document.getElementById("lang-en").classList.toggle("active", state.lang === "en");
    document.getElementById("lang-pt").classList.toggle("active", state.lang === "pt");

    const tbody = document.getElementById("shortcuts-tbody");
    tbody.innerHTML = dict.shortcuts.map(([key, action]) => `
      <tr>
        <td class="mono" style="font-weight:600;white-space:nowrap;">${escapeHtml(key)}</td>
        <td style="color:var(--muted);">${escapeHtml(action)}</td>
      </tr>
    `).join("");

    const cliList = document.getElementById("cli-list");
    cliList.innerHTML = dict.cliItems.map((item, idx) => `
      <div class="cli-item">
        <div class="cli-item-top">
          <span class="cli-desc">${escapeHtml(item.desc)}</span>
          <button type="button" data-cli-idx="${idx}" class="btn-outline copy-cli-btn">${escapeHtml(dict.copyBtn)}</button>
        </div>
        <pre class="mono">${escapeHtml(item.cmd)}</pre>
      </div>
    `).join("");

    cliList.querySelectorAll(".copy-cli-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = dict.cliItems[Number(btn.getAttribute("data-cli-idx"))];
        copyText(item.cmd, btn);
      });
    });

    applySiteTheme();
    renderReleaseInfo();
    renderScreenshots();
  }

  function copyText(text, btn) {
    const dict = I18N[state.lang];
    const done = () => {
      btn.textContent = dict.copiedBtn;
      setTimeout(() => { btn.textContent = I18N[state.lang].copyBtn; }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, cb) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    document.body.removeChild(ta);
    cb();
  }

  function stepMatch(delta) {
    const logObj = state.activeTab && state.logs[state.activeTab];
    if (!logObj) return;
    const { regex } = buildMatcher();
    if (!regex) return;
    let total = 0;
    logObj.lines.forEach((line) => {
      const spans = getLineMatches(line, regex);
      if (!state.filterMode || spans.length > 0) total += spans.length;
    });
    if (total === 0) return;
    state.currentMatchIdx = (state.currentMatchIdx + delta + total) % total;
    renderEditorAndInfoBar();
  }

  function openSearchBar(filterMode) {
    state.searchOpen = true;
    state.filterMode = filterMode;
    renderApp();
    document.getElementById("search-input").focus();
  }

  function clearActiveView() {
    if (!state.activeTab || !state.logs[state.activeTab]) return;
    state.logs[state.activeTab].lines = [];
    state.logs[state.activeTab].status = "unchanged";
    renderApp();
  }

  function reloadActiveTab() {
    if (!state.activeTab || !INITIAL_LOGS[state.activeTab]) return;
    state.logs[state.activeTab] = JSON.parse(JSON.stringify(INITIAL_LOGS[state.activeTab]));
    renderApp();
  }

  function closeCurrentTab() {
    if (!state.activeTab) return;
    delete state.logs[state.activeTab];
    const keys = Object.keys(state.logs);
    state.activeTab = keys.length ? keys[0] : null;
    renderApp();
  }

  function restoreAllTabs() {
    state.logs = JSON.parse(JSON.stringify(INITIAL_LOGS));
    state.activeTab = "app.log";
    renderApp();
  }

  function cycleTheme() {
    const keys = Object.keys(THEMES);
    const next = keys[(keys.indexOf(state.themeKey) + 1) % keys.length];
    state.themeKey = next;
    document.getElementById("sim-theme-select").value = next;
  }

  function appendSimulatedLine() {
    if (!state.activeTab || !state.logs[state.activeTab]) return;
    const logObj = state.logs[state.activeTab];
    const now = new Date();
    const ts = now.toISOString().replace("T", " ").slice(0, 23).replace(".", ",");
    const sample = STREAM_SAMPLES[state.streamIndex % STREAM_SAMPLES.length];
    state.streamIndex += 1;
    logObj.lines.push(`${ts} ${sample}`);
    if (logObj.lines.length > 50) logObj.lines.shift();
    logObj.status = sample.includes(" ERROR ") ? "error" : "changed";
    renderTabs();
    renderEditorAndInfoBar();
  }

  // Initialization
  const simThemeSelect = document.getElementById("sim-theme-select");
  Object.entries(THEMES).forEach(([key, t]) => {
    const opt = document.createElement("option");
    opt.value = key;
    opt.textContent = t.label;
    simThemeSelect.appendChild(opt);
  });
  simThemeSelect.value = state.themeKey;

  simThemeSelect.addEventListener("change", (e) => {
    state.themeKey = e.target.value;
    renderApp();
  });

  const textColEl = document.getElementById("text-col");
  const gutterColEl = document.getElementById("gutter-col");
  textColEl.addEventListener("scroll", syncScrollbars);
  gutterColEl.addEventListener("scroll", () => { textColEl.scrollTop = gutterColEl.scrollTop; syncScrollbars(); });
  document.getElementById("vs-up").addEventListener("click", () => { textColEl.scrollTop -= 48; });
  document.getElementById("vs-down").addEventListener("click", () => { textColEl.scrollTop += 48; });
  document.getElementById("hs-left").addEventListener("click", () => { textColEl.scrollLeft -= 80; });
  document.getElementById("hs-right").addEventListener("click", () => { textColEl.scrollLeft += 80; });

  document.getElementById("shot-dark").addEventListener("click", () => { state.shotMode = "dark"; renderScreenshots(); });
  document.getElementById("shot-light").addEventListener("click", () => { state.shotMode = "light"; renderScreenshots(); });
  document.getElementById("shot-groups").addEventListener("click", () => { state.shotMode = "groups"; renderScreenshots(); });
  document.getElementById("shot-themes").addEventListener("click", () => { state.shotMode = "themes"; renderScreenshots(); });
  document.getElementById("shot-both").addEventListener("click", () => { state.shotMode = "both"; renderScreenshots(); });

  const qsModal = document.getElementById("quick-switcher-modal");
  const qsInput = document.getElementById("qs-input");
  const qsList = document.getElementById("qs-list");
  let qsSelectedIdx = 0;

  function renderQuickSwitcher() {
    const q = (qsInput.value || "").trim().toLowerCase();
    const entries = Object.entries(state.logs).filter(([name, info]) => {
      if (!q) return true;
      return (
        name.toLowerCase().includes(q) ||
        (info.path || "").toLowerCase().includes(q) ||
        (info.group || "").toLowerCase().includes(q)
      );
    });
    if (qsSelectedIdx >= entries.length) qsSelectedIdx = Math.max(0, entries.length - 1);
    qsList.innerHTML = "";
    entries.forEach(([name, info], idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "qs-item" + (idx === qsSelectedIdx ? " active" : "");
      const gColor = info.group ? TAB_GROUPS[info.group] : "#888";
      btn.innerHTML = `<span class="mono">${escapeHtml(name)}</span><span class="qs-item-meta">${info.group ? `<span class="group-dot" style="background:${gColor}"></span><span>${escapeHtml(info.group)}</span>` : ""}</span>`;
      btn.addEventListener("click", () => {
        state.activeTab = name;
        state.activeGroupFilter = "";
        qsModal.classList.add("hidden");
        renderApp();
      });
      qsList.appendChild(btn);
    });
  }

  function openQuickSwitcher() {
    qsModal.classList.remove("hidden");
    qsInput.value = "";
    qsSelectedIdx = 0;
    renderQuickSwitcher();
    qsInput.focus();
  }

  document.getElementById("sim-quick-switch").addEventListener("click", openQuickSwitcher);
  qsInput.addEventListener("input", () => { qsSelectedIdx = 0; renderQuickSwitcher(); });
  qsInput.addEventListener("keydown", (e) => {
    const items = qsList.querySelectorAll(".qs-item");
    if (e.key === "Escape") {
      qsModal.classList.add("hidden");
    } else if (e.key === "ArrowDown" && items.length) {
      e.preventDefault();
      qsSelectedIdx = (qsSelectedIdx + 1) % items.length;
      renderQuickSwitcher();
    } else if (e.key === "ArrowUp" && items.length) {
      e.preventDefault();
      qsSelectedIdx = (qsSelectedIdx - 1 + items.length) % items.length;
      renderQuickSwitcher();
    } else if (e.key === "Enter" && items[qsSelectedIdx]) {
      e.preventDefault();
      items[qsSelectedIdx].click();
    }
  });
  qsModal.addEventListener("click", (e) => {
    if (e.target === qsModal) qsModal.classList.add("hidden");
  });

  const GROUP_COLORS = ["#7aa2f7", "#9ece6a", "#e0af68", "#f7768e", "#bb9af7", "#7dcfff", "#ff9e64"];
  const ngModal = document.getElementById("new-group-modal");
  const ngInput = document.getElementById("ng-input");
  const ngColors = document.getElementById("ng-colors");
  const ngAssignActive = document.getElementById("ng-assign-active");
  let ngSelectedColor = GROUP_COLORS[0];

  function renderNgColors() {
    ngColors.innerHTML = "";
    GROUP_COLORS.forEach((hex) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "ng-color-btn" + (hex === ngSelectedColor ? " selected" : "");
      b.style.backgroundColor = hex;
      b.setAttribute("aria-label", hex);
      b.addEventListener("click", () => {
        ngSelectedColor = hex;
        renderNgColors();
      });
      ngColors.appendChild(b);
    });
  }

  function openNewGroupModal() {
    const dict = I18N[state.lang];
    ngInput.placeholder = dict.ngPlaceholder || "Group name";
    ngInput.value = "";
    ngSelectedColor = GROUP_COLORS[Object.keys(TAB_GROUPS).length % GROUP_COLORS.length];
    ngAssignActive.checked = Boolean(state.activeTab);
    renderNgColors();
    ngModal.classList.remove("hidden");
    ngInput.focus();
  }

  function createNewGroup() {
    const name = (ngInput.value || "").trim();
    if (!name) {
      ngInput.focus();
      return;
    }
    TAB_GROUPS[name] = ngSelectedColor;
    if (ngAssignActive.checked && state.activeTab && state.logs[state.activeTab]) {
      state.logs[state.activeTab].group = name;
    }
    ngModal.classList.add("hidden");
    renderApp();
  }

  document.getElementById("ng-cancel").addEventListener("click", () => ngModal.classList.add("hidden"));
  document.getElementById("ng-create").addEventListener("click", createNewGroup);
  ngInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      createNewGroup();
    } else if (e.key === "Escape") {
      ngModal.classList.add("hidden");
    }
  });
  ngModal.addEventListener("click", (e) => {
    if (e.target === ngModal) ngModal.classList.add("hidden");
  });

  document.getElementById("toggle-site-mode").addEventListener("click", () => {
    state.siteTheme = state.siteTheme === "dark" ? "light" : "dark";
    try { localStorage.setItem("pulsetail_site_theme", state.siteTheme); } catch (_) {}
    applySiteTheme();
  });

  document.getElementById("lang-en").addEventListener("click", () => {
    state.lang = "en";
    try { localStorage.setItem("pulsetail_site_lang", "en"); } catch (_) {}
    renderStaticContent();
    renderApp();
  });

  document.getElementById("lang-pt").addEventListener("click", () => {
    state.lang = "pt";
    try { localStorage.setItem("pulsetail_site_lang", "pt"); } catch (_) {}
    renderStaticContent();
    renderApp();
  });

  document.querySelectorAll(".menu-btn").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const key = btn.getAttribute("data-menu");
      state.openMenu = state.openMenu === key ? null : key;
      renderApp();
    });
  });

  document.addEventListener("click", () => {
    if (state.openMenu) {
      state.openMenu = null;
      renderApp();
    }
  });

  document.getElementById("tb-open").addEventListener("click", restoreAllTabs);
  document.getElementById("tb-highlighting").addEventListener("click", (e) => {
    e.stopPropagation();
    document.getElementById("hl-popover").classList.toggle("hidden");
  });
  document.getElementById("hl-close").addEventListener("click", () => {
    document.getElementById("hl-popover").classList.add("hidden");
  });
  document.getElementById("rule-error").addEventListener("change", (e) => { state.rules.error = e.target.checked; renderEditorAndInfoBar(); });
  document.getElementById("rule-info").addEventListener("change", (e) => { state.rules.info = e.target.checked; renderEditorAndInfoBar(); });
  document.getElementById("rule-warn").addEventListener("change", (e) => { state.rules.warn = e.target.checked; renderEditorAndInfoBar(); });

  document.getElementById("tb-follow-chk").addEventListener("change", (e) => {
    state.followTail = e.target.checked;
    renderEditorAndInfoBar();
  });
  document.getElementById("tb-encoding").addEventListener("change", (e) => {
    if (state.activeTab && state.logs[state.activeTab]) {
      state.logs[state.activeTab].encoding = e.target.value;
      renderEditorAndInfoBar();
    }
  });

  const searchInput = document.getElementById("search-input");
  searchInput.value = state.query;
  searchInput.addEventListener("input", (e) => {
    state.query = e.target.value;
    state.currentMatchIdx = 0;
    renderEditorAndInfoBar();
  });
  document.getElementById("sb-prev").addEventListener("click", () => stepMatch(-1));
  document.getElementById("sb-next").addEventListener("click", () => stepMatch(1));
  document.getElementById("opt-case").addEventListener("change", (e) => { state.caseSensitive = e.target.checked; state.currentMatchIdx = 0; renderEditorAndInfoBar(); });
  document.getElementById("opt-regex").addEventListener("change", (e) => { state.useRegex = e.target.checked; state.currentMatchIdx = 0; renderEditorAndInfoBar(); });
  document.getElementById("opt-filter").addEventListener("change", (e) => { state.filterMode = e.target.checked; state.currentMatchIdx = 0; renderEditorAndInfoBar(); });
  document.getElementById("sb-close").addEventListener("click", () => {
    state.searchOpen = false;
    state.filterMode = false;
    renderApp();
  });

  document.getElementById("sim-add-line").addEventListener("click", appendSimulatedLine);
  document.getElementById("sim-stream-btn").addEventListener("click", () => {
    state.autoStream = !state.autoStream;
    if (state.autoStream) state.followTail = true;
    renderStaticContent();
    renderApp();
  });
  document.getElementById("sim-toggle-find").addEventListener("click", () => {
    state.searchOpen = !state.searchOpen;
    if (!state.searchOpen) state.filterMode = false;
    renderApp();
    if (state.searchOpen) searchInput.focus();
  });
  document.getElementById("sim-show-menu").addEventListener("click", () => {
    state.menuHidden = false;
    renderApp();
  });

  document.querySelectorAll(".quick-query").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.searchOpen = true;
      state.query = btn.getAttribute("data-query");
      state.useRegex = btn.getAttribute("data-regex") === "true";
      state.filterMode = btn.getAttribute("data-filter") === "true";
      state.currentMatchIdx = 0;
      searchInput.value = state.query;
      renderApp();
    });
  });

  window.addEventListener("keydown", (e) => {
    if (e.altKey && e.key.toLowerCase() === "m") {
      e.preventDefault();
      state.menuHidden = !state.menuHidden;
      renderApp();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "p") {
      e.preventDefault();
      openQuickSwitcher();
    }
  });
  window.addEventListener("resize", syncScrollbars);

  setInterval(() => {
    if (state.autoStream && state.followTail) appendSimulatedLine();
  }, 2400);

  renderThemeSwatches();
  renderStaticContent();
  renderApp();
  fetchLatestRelease();
})();
