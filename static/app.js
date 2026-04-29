const colors = {
  green: '#98e6b1',
  cyan: '#74d8ef',
  pink: '#f07aaa',
  purple: '#b99cff',
  yellow: '#f0d36b',
  muted: '#747891',
  grid: '#34364c'
};

const log = [];
let lastSnapshot = null;

function $(id) {
  return document.getElementById(id);
}

function setText(id, value) {
  const el = $(id);
  if (el) el.textContent = value;
}

function addLog(message) {
  const now = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  log.unshift({ time: now, message });
  while (log.length > 8) log.pop();
  $('eventLog').innerHTML = log.map(item => (
    `<div class="log-row"><time>${item.time}</time><span>${item.message}</span></div>`
  )).join('');
}

function fitCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
    canvas.width = width * dpr;
    canvas.height = height * dpr;
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, width, height };
}

function drawSpark(id, series, color) {
  const canvas = $(id);
  if (!canvas || !series) return;
  const { ctx, width, height } = fitCanvas(canvas);
  ctx.clearRect(0, 0, width, height);
  const max = Math.max(...series, 1);
  const min = Math.min(0, ...series);
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.4;
  ctx.shadowColor = color;
  ctx.shadowBlur = 5;
  ctx.beginPath();
  series.forEach((value, index) => {
    const x = (index / Math.max(series.length - 1, 1)) * width;
    const y = height - ((value - min) / Math.max(max - min, 1)) * (height - 4) - 2;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
  ctx.shadowBlur = 0;
}

function drawBars(id, series, color) {
  const canvas = $(id);
  if (!canvas || !series) return;
  const { ctx, width, height } = fitCanvas(canvas);
  ctx.clearRect(0, 0, width, height);
  ctx.strokeStyle = colors.grid;
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = (height / 4) * i;
    ctx.globalAlpha = 0.45;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  const barWidth = width / Math.max(series.length, 1);
  series.forEach((value, index) => {
    const h = (Math.min(value, 100) / 100) * (height - 4);
    ctx.fillStyle = color;
    ctx.fillRect(index * barWidth + 1, height - h - 2, Math.max(1, barWidth - 2), h);
  });
}

function drawNetworkChart(metrics) {
  const down = metrics.history.networkDown || [];
  const up = metrics.history.networkUp || [];
  drawSpark('networkChart', down.map((value, index) => value + (up[index] || 0)), colors.cyan);
}

function render(metrics) {
  const battery = metrics.battery;
  const batteryLabel = battery.available ? `${battery.percent}%` : 'N/A';

  setText('clock', metrics.timestamp);
  setText('batteryTop', battery.available ? `${battery.percent}% ${battery.eta}` : 'No battery');
  setText('netTop', `${metrics.network.downMbps}↓ / ${metrics.network.upMbps}↑ MB/s`);
  setText('updated', `Updated ${metrics.timestamp}`);

  setText('cpuPercent', `${metrics.cpu.percent}%`);
  setText('cpuExtra', `${metrics.cpu.countPhysical || '-'}P/${metrics.cpu.countLogical || '-'}L`);
  setText('memPercent', `${metrics.memory.percent}%`);
  setText('memExtra', `${metrics.memory.usedGb}/${metrics.memory.totalGb} GB`);
  setText('diskPercent', `${metrics.disk.percent}%`);
  setText('diskExtra', `${metrics.disk.usedGb}/${metrics.disk.totalGb} GB`);
  setText('downSpeed', metrics.network.downMbps.toFixed(1));
  setText('upSpeed', metrics.network.upMbps.toFixed(1));

  setText('batteryPercent', batteryLabel);
  setText('batteryPower', battery.powerWatts != null ? `${battery.powerWatts} W` : 'Measuring...');
  setText('batteryEta', battery.eta);
  setText('batteryStatus', battery.status);
  setText('uptime', metrics.uptime);
  $('batteryBar').style.width = battery.available ? `${battery.percent}%` : '0%';

  setText('resolution', metrics.display.resolution);
  setText('refreshRate', metrics.display.refreshRate);
  setText('hostname', metrics.system.hostname);
  setText('bootTime', metrics.system.bootTime);

  setText('wifiName', metrics.network.wifi);
  setText('ipAddress', metrics.network.ip);
  setText('recvTotal', `${metrics.network.bytesRecvGb} GB`);
  setText('sentTotal', `${metrics.network.bytesSentGb} GB`);

  const tempEntries = Object.entries(metrics.sensors.temperatures || {});
  const fanEntries = metrics.sensors.fansRpm || [];
  setText('temps', tempEntries.length ? tempEntries.map(([name, value]) => `${name}:${value}°C`).join(' · ') : 'Unavailable');
  setText('fans', fanEntries.length ? fanEntries.map(value => `${Math.round(value)} RPM`).join(' · ') : 'Unavailable');
  setText('cpuFreq', metrics.cpu.frequencyMHz ? `${metrics.cpu.frequencyMHz} MHz` : 'Unavailable');

  drawSpark('cpuSpark', metrics.history.cpu, colors.green);
  drawSpark('memSpark', metrics.history.memory, colors.pink);
  drawSpark('diskSpark', metrics.history.disk, colors.yellow);
  drawSpark('downSpark', metrics.history.networkDown, colors.cyan);
  drawSpark('upSpark', metrics.history.networkUp, colors.purple);
  drawBars('cpuHistory', metrics.history.cpu, colors.green);
  drawBars('memHistory', metrics.history.memory, colors.pink);
  drawBars('diskHistory', metrics.history.disk, colors.yellow);
  drawNetworkChart(metrics);

  if (!lastSnapshot) {
    addLog(`Started on <b>${metrics.system.hostname}</b>`);
  } else {
    if (Math.abs(metrics.cpu.percent - lastSnapshot.cpu.percent) >= 25) addLog(`CPU changed to <b>${metrics.cpu.percent}%</b>`);
    if (battery.available && lastSnapshot.battery.available && battery.percent !== lastSnapshot.battery.percent) addLog(`Battery now <b>${battery.percent}%</b>`);
  }
  lastSnapshot = metrics;
}

async function refresh() {
  try {
    const response = await fetch('/api/metrics', { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const metrics = await response.json();
    render(metrics);
    setText('commandText', 'streaming real Windows metrics');
  } catch (error) {
    setText('commandText', `connection error: ${error.message}`);
    addLog(`<b>API error</b>: ${error.message}`);
  }
}

window.addEventListener('resize', () => {
  if (lastSnapshot) render(lastSnapshot);
});

refresh();
setInterval(refresh, 1000);
