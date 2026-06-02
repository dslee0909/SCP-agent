# SCP Agent Dashboard

Futuristic semiconductor AI monitoring dashboard for the SCP Agent thesis demo.

## Folder Structure

```txt
scp-agent-dashboard/
├─ index.html
├─ package.json
├─ postcss.config.js
├─ tailwind.config.js
├─ vite.config.js
└─ src/
   ├─ App.jsx
   ├─ main.jsx
   ├─ charts/
   │  └─ sensorChartTheme.js
   ├─ components/
   │  ├─ AIDataFlow.jsx
   │  ├─ AnalyzeControls.jsx
   │  ├─ CaseDetectionPanel.jsx
   │  ├─ ChamberList.jsx
   │  ├─ ChamberOverview.jsx
   │  ├─ Header.jsx
   │  ├─ RecommendationCard.jsx
   │  ├─ SensorAnalytics.jsx
   │  ├─ StreamingReport.jsx
   │  └─ WaferPanel.jsx
   ├─ hooks/
   │  └─ useElementSize.js
   ├─ pages/
   │  └─ DashboardPage.jsx
   ├─ services/
   │  └─ api.js
   ├─ stores/
   │  └─ dashboardStore.js
   ├─ styles/
   │  └─ globals.css
   ├─ three/
   │  ├─ FabCommandCenter.jsx
   │  └─ WaferVisualizer.jsx
   └─ utils/
      └─ format.js
```

## Run

```bash
npm install
npm run dev
```

Open:

```txt
http://localhost:5173
```

The Vite dev server proxies `/api/*` to `http://localhost:8000`.

## Backend

Start the SCP Agent backend first:

```bash
ollama run qwen2.5:7b
python api_server.py
```

If the backend is not running, the dashboard uses built-in demo fallback data so the UI can still be reviewed.
