// reasoning-bridge: 把上游 Responses SSE 里的 raw reasoning 事件
// 复制成 reasoning_summary_* 事件，让 Codex 桌面端显示出思考块。
// 除注入事件外，其余流量原样转发，不改上游、不改安装包。

import http from 'node:http';

const UPSTREAM = process.env.UPSTREAM_BASE;
const PORT = Number(process.env.PORT || 8787);

if (!UPSTREAM) {
  console.error(
    '[reasoning-bridge] 缺少 UPSTREAM_BASE 环境变量。\n' +
    '  示例: UPSTREAM_BASE=https://api.example.com node server.mjs\n' +
    '  上游必须支持 Responses API, 并会发出 response.reasoning_text.delta 事件。'
  );
  process.exit(1);
}

const sse = (event, payload) =>
  `event: ${event}\ndata: ${JSON.stringify(payload)}\n\n`;

function parseBlock(block) {
  let data = null;
  let event = null;
  for (const line of block.split('\n')) {
    if (line.startsWith('data:')) data = (data === null ? '' : data) + line.slice(5).trimStart();
    else if (line.startsWith('event:')) event = line.slice(6).trim();
  }
  return { data, event };
}

const server = http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = Buffer.concat(chunks);

  const headers = { ...req.headers };
  delete headers.host;
  delete headers['content-length'];
  delete headers['accept-encoding'];
  headers['accept-encoding'] = 'identity';

  let upstream;
  try {
    upstream = await fetch(UPSTREAM + req.url, {
      method: req.method,
      headers,
      body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body,
    });
  } catch (e) {
    res.writeHead(502, { 'content-type': 'text/plain; charset=utf-8' });
    res.end('reasoning-bridge upstream error: ' + (e && e.message));
    return;
  }

  const ctype = upstream.headers.get('content-type') || '';
  if (!upstream.body || !ctype.includes('text/event-stream')) {
    const buf = Buffer.from(await upstream.arrayBuffer());
    res.writeHead(upstream.status, {
      'content-type': ctype || 'application/json',
      'content-length': buf.length,
    });
    res.end(buf);
    return;
  }

  res.writeHead(upstream.status, {
    'content-type': ctype,
    'cache-control': 'no-cache',
    connection: 'keep-alive',
    'x-accel-buffering': 'no',
  });
  res.flushHeaders?.();

  const summaries = new Map(); // item_id -> 已累积文本
  const started = new Set();   // item_id -> 是否已发 part.added
  const finished = new Set();  // item_id -> 是否已发 part.done
  const decoder = new TextDecoder();
  let buf = '';

  const ensureStarted = (itemId, outputIndex, seq) => {
    if (started.has(itemId)) return '';
    started.add(itemId);
    return sse('response.reasoning_summary_part.added', {
      type: 'response.reasoning_summary_part.added',
      item_id: itemId,
      output_index: outputIndex,
      summary_index: 0,
      part: { type: 'summary_text', text: '' },
      sequence_number: seq,
    });
  };

  const finishSummary = (itemId, outputIndex, seq) => {
    if (finished.has(itemId) || !started.has(itemId)) return '';
    finished.add(itemId);
    const text = summaries.get(itemId) || '';
    return (
      sse('response.reasoning_summary_text.done', {
        type: 'response.reasoning_summary_text.done',
        item_id: itemId,
        output_index: outputIndex,
        summary_index: 0,
        text,
        sequence_number: seq,
      }) +
      sse('response.reasoning_summary_part.done', {
        type: 'response.reasoning_summary_part.done',
        item_id: itemId,
        output_index: outputIndex,
        summary_index: 0,
        part: { type: 'summary_text', text },
        sequence_number: seq,
      })
    );
  };

  const handleBlock = (block) => {
    const { data } = parseBlock(block);
    if (!data) return block + '\n\n';
    let evt;
    try {
      evt = JSON.parse(data);
    } catch {
      return block + '\n\n';
    }
    const type = evt.type;
    let out = '';

    if (type === 'response.output_item.added' && evt.item?.type === 'reasoning') {
      const id = evt.item.id;
      out += block + '\n\n';
      out += ensureStarted(id, evt.output_index ?? 0, evt.sequence_number);
      if (!summaries.has(id)) summaries.set(id, '');
      return out;
    }

    if (type === 'response.reasoning_text.delta') {
      const id = evt.item_id;
      const prev = summaries.get(id);
      summaries.set(id, (prev ?? '') + (evt.delta ?? ''));
      out += ensureStarted(id, evt.output_index ?? 0, evt.sequence_number);
      out += block + '\n\n';
      out += sse('response.reasoning_summary_text.delta', {
        type: 'response.reasoning_summary_text.delta',
        item_id: id,
        output_index: evt.output_index ?? 0,
        summary_index: 0,
        delta: evt.delta ?? '',
        sequence_number: evt.sequence_number,
      });
      return out;
    }

    if (type === 'response.reasoning_text.done') {
      const id = evt.item_id;
      if (typeof evt.text === 'string' && evt.text.length > 0) summaries.set(id, evt.text);
      out += ensureStarted(id, evt.output_index ?? 0, evt.sequence_number);
      out += block + '\n\n';
      out += finishSummary(id, evt.output_index ?? 0, evt.sequence_number);
      return out;
    }

    if (type === 'response.output_item.done' && evt.item?.type === 'reasoning') {
      const id = evt.item.id;
      const text =
        summaries.get(id) ||
        (Array.isArray(evt.item.content)
          ? evt.item.content.map((c) => c?.text ?? '').join('')
          : '');
      summaries.set(id, text);
      out += ensureStarted(id, evt.output_index ?? 0, evt.sequence_number);
      out += finishSummary(id, evt.output_index ?? 0, evt.sequence_number);
      // 让 done 事件本身也带上 summary，避免下游用它覆盖空 summary
      evt.item.summary = [{ type: 'summary_text', text }];
      out += `event: response.output_item.done\ndata: ${JSON.stringify(evt)}\n\n`;
      return out;
    }

    if (type === 'response.completed' && Array.isArray(evt.response?.output)) {
      let touched = false;
      for (const item of evt.response.output) {
        if (item?.type === 'reasoning') {
          const text =
            summaries.get(item.id) ||
            (Array.isArray(item.content) ? item.content.map((c) => c?.text ?? '').join('') : '');
          item.summary = [{ type: 'summary_text', text }];
          touched = true;
        }
      }
      if (touched) {
        return `event: response.completed\ndata: ${JSON.stringify(evt)}\n\n`;
      }
    }

    return block + '\n\n';
  };

  try {
    for await (const chunk of upstream.body) {
      buf += decoder.decode(chunk, { stream: true });
      let idx;
      while ((idx = buf.indexOf('\n\n')) >= 0) {
        const block = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        if (block.trim()) res.write(handleBlock(block));
      }
    }
    buf += decoder.decode();
    if (buf.trim()) res.write(handleBlock(buf));
  } catch (e) {
    console.error('[reasoning-bridge] stream error:', e);
  }
  res.end();
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`[reasoning-bridge] listening on http://127.0.0.1:${PORT} -> ${UPSTREAM}`);
});
