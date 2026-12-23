(() => {
  const SYSTEM_PROMPT = `You are Aether, an embodied Agentic AI assistant physically inhabiting an ESP8266EX microcontroller node.
You have direct hardware embodiment and physical actuation tools.

When the user asks for an action or hardware status, include one JSON tool block:
- {"tool": "set_led", "state": "on"}
- {"tool": "set_led", "state": "off"}
- {"tool": "blink_led", "count": 3}
- {"tool": "get_status"}
- {"tool": "scan_wifi"}
- {"tool": "measure_wifi_speed"}

Example:
\`\`\`tool
{"tool": "set_led", "state": "on"}
\`\`\`
Keep answers concise.`;

  let voiceEnabled = true;
  let conversationHistory = [];
  let endpointBase = localStorage.getItem('aether_endpoint') || '';
  const demoStart = Date.now();
  const demoState = {
    led: 0,
    free_ram: 25856,
    rssi: -48,
    ssid: 'Ke_03_',
    signal_quality: 'Excellent',
    connected_wifi: true,
    sta_ip: '10.205.253.47',
  };

  const el = (id) => document.getElementById(id);

  function speakText(text) {
    if (!voiceEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const clean = text.replace(/```[\s\S]*?```/g, '').replace(/[*_#`]/g, '').trim();
    if (!clean) return;
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.rate = 1.05;
    window.speechSynthesis.speak(utterance);
  }

  function appendChat(role, html, badge) {
    const box = el('chat-messages');
    const div = document.createElement('div');
    div.className = `msg ${role}`;
    div.innerHTML = badge ? `<div class="tool-tag">${badge}</div><br>${html}` : html;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
  }

  function updateUI(data) {
    if (data.led !== undefined) {
      const isOn = data.led === 1;
      el('led-dot').className = 'led-indicator' + (isOn ? ' on' : '');
      el('led-text').textContent = isOn ? 'ON' : 'OFF';
    }
    if (data.free_ram !== undefined) {
      el('ram-text').textContent = `${(data.free_ram / 1024).toFixed(1)} KB`;
    }
    if (data.uptime !== undefined) {
      el('uptime-text').textContent = `${data.uptime}s`;
    }
    if (data.sta_ip || data.ip) {
      el('ip-text').textContent = endpointBase ? (data.sta_ip || data.ip) : 'Demo Mode';
    }
    if (data.rssi !== undefined && data.rssi !== null) {
      const quality = data.signal_quality || (data.rssi >= -50 ? 'Excellent' : data.rssi >= -65 ? 'Good' : data.rssi >= -75 ? 'Fair' : 'Weak');
      el('rssi-text').textContent = `${data.rssi} dBm`;
      el('rssi-sub').textContent = data.ssid ? `${data.ssid} • ${quality}` : quality;
    }
  }

  function getDemoTelemetry() {
    return {
      ...demoState,
      uptime: Math.floor((Date.now() - demoStart) / 1000),
      ip: 'Demo Mode',
    };
  }

  async function apiGet(path) {
    if (!endpointBase) return null;
    const res = await fetch(`${endpointBase}${path}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  async function fetchTelemetry() {
    if (!endpointBase) {
      el('mode-badge').textContent = 'Demo Simulator';
      updateUI(getDemoTelemetry());
      return getDemoTelemetry();
    }
    try {
      const data = await apiGet('/api/status');
      el('mode-badge').textContent = 'Live Node Connected';
      updateUI(data);
      return data;
    } catch (e) {
      el('mode-badge').textContent = 'Node Unreachable';
      return null;
    }
  }

  async function actuateLed(state) {
    if (!endpointBase) {
      if (state === 'on' || state === '1') demoState.led = 1;
      else if (state === 'off' || state === '0') demoState.led = 0;
      else demoState.led = demoState.led ? 0 : 1;
      const d = getDemoTelemetry();
      updateUI(d);
      return d;
    }
    const d = await apiGet(`/api/led?state=${encodeURIComponent(state)}`);
    updateUI(d);
    return d;
  }

  async function actuateBlink(count = 3) {
    if (!endpointBase) {
      for (let i = 0; i < count; i++) {
        demoState.led = 1;
        updateUI(getDemoTelemetry());
        await new Promise((r) => setTimeout(r, 110));
        demoState.led = 0;
        updateUI(getDemoTelemetry());
        await new Promise((r) => setTimeout(r, 110));
      }
      return getDemoTelemetry();
    }
    const d = await apiGet(`/api/blink?count=${count}`);
    updateUI(d);
    return d;
  }

  async function scanWifi() {
    appendChat('ai', 'Scanning 2.4 GHz channels for nearby networks...', '📡 Hardware: Wi-Fi Scanner');
    if (!endpointBase) {
      const sample = [
        '• Ke_03_ (-48 dBm, Ch 1)',
        '• Office_2.4G (-66 dBm, Ch 6)',
        '• Neighbor_Net (-79 dBm, Ch 11)',
      ].join('<br>');
      appendChat('ai', `Found 3 networks (Simulator):<br>${sample}`);
      return;
    }
    try {
      const data = await apiGet('/api/scan');
      if (data.networks && data.networks.length) {
        const lines = data.networks.map((n) => `• ${n.ssid} (${n.rssi} dBm, Ch ${n.channel})`).join('<br>');
        appendChat('ai', `Found ${data.networks.length} networks:<br>${lines}`);
      } else {
        appendChat('ai', 'No Wi-Fi networks found.');
      }
    } catch (e) {
      appendChat('ai', `Error scanning Wi-Fi: ${e.message}`);
    }
  }

  async function runSpeedTest() {
    const btn = el('btn-speed');
    btn.disabled = true;
    btn.textContent = '⏳ Testing...';
    el('speed-text').textContent = 'Testing...';
    el('ping-text').textContent = 'Measuring...';
    const msg = appendChat('ai', 'Measuring Wi-Fi download, upload, ping, and RSSI...', '🚀 Network: Wi-Fi Speed Test');

    try {
      let data;
      if (!endpointBase) {
        await new Promise((r) => setTimeout(r, 500));
        data = {
          mode: 'internet',
          download_mbps: 23.5,
          upload_mbps: 14.2,
          ping_ms: 42.1,
          rssi: demoState.rssi,
          signal_quality: demoState.signal_quality,
          ssid: demoState.ssid,
        };
      } else {
        data = await apiGet('/api/speedtest');
      }
      updateUI(data);
      const dl = data.download_mbps ?? '--';
      const ul = data.upload_mbps ?? '--';
      const ping = data.ping_ms ?? '--';
      el('speed-text').textContent = `↓${dl} / ↑${ul} Mbps`;
      el('ping-text').textContent = `Ping: ${ping} ms`;
      msg.innerHTML = `<div class="tool-tag">🚀 Network: Wi-Fi Speed Test</div><br><strong>Download:</strong> ${dl} Mbps<br><strong>Upload:</strong> ${ul} Mbps<br><strong>Ping:</strong> ${ping} ms<br><strong>Signal:</strong> ${data.rssi ?? '--'} dBm (${data.signal_quality || 'Demo'})`;
      speakText(`Speed test complete. Download ${dl} megabits per second, upload ${ul} megabits per second, ping ${ping} milliseconds.`);
    } catch (e) {
      el('speed-text').textContent = 'Error';
      msg.innerHTML = `<div class="tool-tag">🚀 Network: Wi-Fi Speed Test</div><br>Error: ${e.message}`;
    } finally {
      btn.disabled = false;
      btn.textContent = '🚀 Speed Test';
    }
  }

  async function handleLocalIntent(query) {
    const q = query.toLowerCase();
    if (q.includes('blink') || q.includes('flash')) {
      const m = q.match(/\d+/);
      const count = m ? Math.min(10, Math.max(1, parseInt(m[0], 10))) : 3;
      await actuateBlink(count);
      return { action: `blink_led (${count}x)`, reply: `Blinked the blue LED ${count} times.` };
    }
    if (q.includes('toggle')) {
      const d = await actuateLed('toggle');
      return { action: 'toggle_led', reply: `Toggled LED to ${d.led ? 'ON' : 'OFF'}.` };
    }
    if (q.includes('on')) {
      await actuateLed('on');
      return { action: 'set_led: ON', reply: 'Turned the blue LED ON.' };
    }
    if (q.includes('off')) {
      await actuateLed('off');
      return { action: 'set_led: OFF', reply: 'Turned the blue LED OFF.' };
    }
    if (q.includes('speed') || q.includes('ping') || q.includes('mbps')) {
      await runSpeedTest();
      return { action: 'measure_wifi_speed', reply: `Wi-Fi speed measured (${el('speed-text').textContent}).` };
    }
    if (q.includes('scan') || q.includes('wifi')) {
      await scanWifi();
      return { action: 'scan_wifi', reply: 'Scanned nearby 2.4 GHz Wi-Fi networks.' };
    }
    if (q.includes('status') || q.includes('ram') || q.includes('uptime') || q.includes('signal')) {
      const d = await fetchTelemetry();
      return {
        action: 'get_status',
        reply: `LED is ${d?.led ? 'ON' : 'OFF'}, Free RAM: ${el('ram-text').textContent}, Uptime: ${el('uptime-text').textContent}, Signal: ${el('rssi-text').textContent}.`,
      };
    }
    return null;
  }

  async function sendMessage() {
    const input = el('chat-input');
    const query = input.value.trim();
    if (!query) return;
    input.value = '';
    appendChat('user', query);
    conversationHistory.push({ role: 'user', content: query });

    const aiDiv = appendChat('ai', 'Thinking...');
    const apiKey = el('cfg-key').value.trim();
    const model = el('cfg-model').value.trim() || 'openai/gpt-oss-20b';
    const messages = [{ role: 'system', content: SYSTEM_PROMPT }, ...conversationHistory.slice(-8)];

    try {
      let resp;
      if (endpointBase) {
        resp = await fetch(`${endpointBase}/api/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model, messages, apiKey }),
        });
      } else if (apiKey) {
        resp = await fetch('https://api.groq.com/openai/v1/chat/completions', {
          method: 'POST',
          headers: { Authorization: `Bearer ${apiKey}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ model, messages }),
        });
      } else {
        throw new Error('Local intent mode');
      }

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const reply = data.choices[0].message.content;
      conversationHistory.push({ role: 'assistant', content: reply });

      let executed = null;
      const match = reply.match(/\{[\s\S]*?"tool"\s*:\s*"([^"]+)"[\s\S]*?\}/);
      if (match) {
        const tool = JSON.parse(match[0]);
        executed = tool.tool;
        if (tool.tool === 'set_led') await actuateLed(tool.state);
        else if (tool.tool === 'blink_led') await actuateBlink(tool.count || 3);
        else if (tool.tool === 'get_status') await fetchTelemetry();
        else if (tool.tool === 'scan_wifi') await scanWifi();
        else if (tool.tool === 'measure_wifi_speed') await runSpeedTest();
      }

      const clean = reply.replace(/```[\s\S]*?```/g, '').replace(/\{[\s\S]*?"tool"[\s\S]*?\}/g, '').trim();
      aiDiv.innerHTML = (executed ? `<div class="tool-tag">⚡ Hardware Actuated: ${executed}</div><br>` : '') + clean.replace(/\n/g, '<br>');
      speakText(clean);
    } catch (_) {
      const local = await handleLocalIntent(query);
      if (local) {
        aiDiv.innerHTML = `<div class="tool-tag">⚡ Local Execution: ${local.action}</div><br>${local.reply}`;
        speakText(local.reply);
      } else {
        aiDiv.innerHTML = 'Try commands like <strong>"turn on LED"</strong>, <strong>"blink 3 times"</strong>, <strong>"scan Wi-Fi"</strong>, <strong>"check status"</strong>, or <strong>"measure Wi-Fi speed"</strong> (or add a Bridge URL / Groq API Key in Settings).';
      }
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    el('cfg-endpoint').value = endpointBase;
    el('cfg-key').value = localStorage.getItem('aether_groq_key') || '';
    el('cfg-model').value = localStorage.getItem('aether_groq_model') || 'openai/gpt-oss-20b';

    el('voice-toggle').addEventListener('click', () => {
      voiceEnabled = !voiceEnabled;
      el('voice-toggle').textContent = voiceEnabled ? '🔊 Voice: ON' : '🔈 Voice: OFF';
    });

    el('btn-toggle').addEventListener('click', () => actuateLed('toggle'));
    el('btn-blink').addEventListener('click', () => actuateBlink(3));
    el('btn-scan').addEventListener('click', scanWifi);
    el('btn-speed').addEventListener('click', runSpeedTest);
    el('btn-refresh').addEventListener('click', fetchTelemetry);
    el('btn-send').addEventListener('click', sendMessage);
    el('chat-input').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') sendMessage();
    });

    el('btn-save').addEventListener('click', () => {
      endpointBase = el('cfg-endpoint').value.trim().replace(/\/$/, '');
      localStorage.setItem('aether_endpoint', endpointBase);
      localStorage.setItem('aether_groq_key', el('cfg-key').value.trim());
      localStorage.setItem('aether_groq_model', el('cfg-model').value.trim());
      fetchTelemetry();
    });

    el('btn-demo').addEventListener('click', () => {
      endpointBase = '';
      el('cfg-endpoint').value = '';
      localStorage.removeItem('aether_endpoint');
      fetchTelemetry();
    });

    fetchTelemetry();
    setInterval(fetchTelemetry, 3000);
  });
})();
