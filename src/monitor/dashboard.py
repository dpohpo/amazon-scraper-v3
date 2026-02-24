"""
Monitoring Dashboard
监控仪表板 - FastAPI + Web UI
"""

import asyncio
from datetime import datetime
from typing import Any, Optional

from loguru import logger

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

from .metrics import MetricsRegistry, get_registry


class Dashboard:
    """监控仪表板"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8080,
        registry: Optional[MetricsRegistry] = None,
    ):
        if not FASTAPI_AVAILABLE:
            raise ImportError("FastAPI required: pip install fastapi uvicorn")

        self.host = host
        self.port = port
        self.registry = registry or get_registry()

        self.app = FastAPI(title="Amazon Scraper V3 Monitor")
        self._setup_routes()
        self._server: Optional[uvicorn.Server] = None
        self._websocket_clients: set[WebSocket] = set()

    def _setup_routes(self) -> None:
        """设置路由"""

        @self.app.get("/")
        async def index():
            """仪表板主页"""
            return HTMLResponse(self._get_dashboard_html())

        @self.app.get("/api/metrics")
        async def get_metrics():
            """获取所有指标"""
            return JSONResponse(self.registry.to_dict())

        @self.app.get("/api/metrics/prometheus")
        async def get_prometheus_metrics():
            """获取 Prometheus 格式指标"""
            text = self.registry.to_prometheus()
            from fastapi.responses import PlainTextResponse
            return PlainTextResponse(text)

        @self.app.get("/api/health")
        async def health_check():
            """健康检查"""
            return JSONResponse({
                "status": "healthy",
                "timestamp": datetime.now().isoformat(),
            })

        @self.app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            """WebSocket 端点 - 实时推送指标"""
            await websocket.accept()
            self._websocket_clients.add(websocket)

            try:
                while True:
                    # 发送当前指标
                    await websocket.send_json({
                        "type": "metrics",
                        "data": self.registry.to_dict(),
                    })
                    await asyncio.sleep(1)  # 每秒更新

            except WebSocketDisconnect:
                self._websocket_clients.discard(websocket)

    def _get_dashboard_html(self) -> str:
        """获取仪表板 HTML"""
        return """<!DOCTYPE html>
<html>
<head>
    <title>Amazon Scraper V3 - Monitor</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #0d1117;
            color: #c9d1d9;
            padding: 20px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding-bottom: 20px;
            border-bottom: 1px solid #30363d;
        }
        .header h1 { font-size: 24px; font-weight: 600; }
        .status {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 6px 12px;
            background: #238636;
            border-radius: 20px;
            font-size: 14px;
        }
        .status.offline { background: #da3633; }
        .status-dot {
            width: 8px;
            height: 8px;
            background: white;
            border-radius: 50%;
            animation: pulse 2s infinite;
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 16px;
            margin-bottom: 20px;
        }
        .metric-card {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 8px;
            padding: 16px;
        }
        .metric-card h3 {
            font-size: 12px;
            color: #8b949e;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
        }
        .metric-value {
            font-size: 32px;
            font-weight: 700;
            color: #58a6ff;
        }
        .metric-type {
            display: inline-block;
            padding: 2px 8px;
            background: #30363d;
            border-radius: 4px;
            font-size: 10px;
            margin-top: 8px;
        }
        .charts {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 16px;
        }
        .chart-card {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 8px;
            padding: 16px;
        }
        .chart-card h3 {
            font-size: 14px;
            margin-bottom: 12px;
        }
        .chart-bar {
            display: flex;
            align-items: center;
            padding: 8px 0;
            border-bottom: 1px solid #21262d;
        }
        .chart-bar:last-child { border-bottom: none; }
        .chart-label {
            width: 120px;
            font-size: 12px;
            color: #8b949e;
        }
        .chart-track {
            flex: 1;
            height: 8px;
            background: #21262d;
            border-radius: 4px;
            margin: 0 12px;
            overflow: hidden;
        }
        .chart-fill {
            height: 100%;
            background: linear-gradient(90deg, #58a6ff, #238636);
            border-radius: 4px;
            transition: width 0.3s;
        }
        .chart-value {
            width: 60px;
            text-align: right;
            font-size: 12px;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>Amazon Scraper V3 - Monitor</h1>
        <div class="status" id="status">
            <div class="status-dot"></div>
            <span>Connected</span>
        </div>
    </div>

    <div class="metrics-grid" id="metrics-grid"></div>

    <div class="charts" id="charts"></div>

    <script>
        const ws = new WebSocket(`ws://${location.host}/ws`);

        ws.onopen = () => {
            document.getElementById('status').classList.remove('offline');
        };

        ws.onclose = () => {
            document.getElementById('status').classList.add('offline');
            document.querySelector('#status span').textContent = 'Disconnected';
        };

        ws.onmessage = (event) => {
            const msg = JSON.parse(event.data);
            if (msg.type === 'metrics') {
                renderMetrics(msg.data);
            }
        };

        function renderMetrics(metrics) {
            const grid = document.getElementById('metrics-grid');
            const charts = document.getElementById('charts');
            grid.innerHTML = '';
            charts.innerHTML = '';

            for (const [name, metric] of Object.entries(metrics)) {
                // Summary cards
                const card = document.createElement('div');
                card.className = 'metric-card';
                card.innerHTML = `
                    <h3>${metric.description || name}</h3>
                    <div class="metric-value">${formatValue(metric.value)}</div>
                    <span class="metric-type">${metric.type}</span>
                `;
                grid.appendChild(card);

                // Charts for histograms
                if (metric.type === 'histogram' && metric.buckets) {
                    const chart = createChart(name, metric.buckets);
                    charts.appendChild(chart);
                }
            }
        }

        function createChart(name, buckets) {
            const card = document.createElement('div');
            card.className = 'chart-card';
            card.innerHTML = `<h3>${name}</h3>`;

            const maxVal = Math.max(...Object.values(buckets));

            for (const [label, value] of Object.entries(buckets)) {
                const bar = document.createElement('div');
                bar.className = 'chart-bar';
                bar.innerHTML = `
                    <span class="chart-label">${label}</span>
                    <div class="chart-track">
                        <div class="chart-fill" style="width: ${(value/maxVal)*100}%"></div>
                    </div>
                    <span class="chart-value">${value}</span>
                `;
                card.appendChild(bar);
            }

            return card;
        }

        function formatValue(val) {
            if (typeof val === 'number') {
                if (val >= 1000000) return (val/1000000).toFixed(1) + 'M';
                if (val >= 1000) return (val/1000).toFixed(1) + 'K';
                return val.toFixed(1);
            }
            return val;
        }

        // Initial fetch
        fetch('/api/metrics').then(r => r.json()).then(renderMetrics);
    </script>
</body>
</html>"""

    async def start(self) -> None:
        """启动仪表板"""
        if self._server is not None:
            return

        config = uvicorn.Config(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info",
        )
        self._server = uvicorn.Server(config)

        logger.info(f"Starting dashboard at http://{self.host}:{self.port}")
        await self._server.serve()

    async def stop(self) -> None:
        """停止仪表板"""
        if self._server:
            self._server.should_exit = True
            self._server = None
            logger.info("Dashboard stopped")

    def run(self) -> None:
        """同步运行（阻塞）"""
        uvicorn.run(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info",
        )
