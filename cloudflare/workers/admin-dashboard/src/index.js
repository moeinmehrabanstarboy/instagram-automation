const PAGE = `<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>ردپای حقیقت | داشبورد</title>
<link rel="stylesheet" href="/dashboard.css"><script src="/dashboard.js" defer></script>
</head>
<body>
<header><div><h1>ردپای حقیقت</h1><p>وضعیت عملیاتی کارخانه محتوای خودکار</p></div><span class="badge">داشبورد خصوصی</span></header>
<section class="panel"><div class="auth"><input id="token" type="password" autocomplete="off" placeholder="کلید دسترسی داشبورد"><button id="load">نمایش وضعیت</button></div><p id="message" class="muted" aria-live="polite">کلید دسترسی فقط برای این درخواست استفاده می‌شود.</p></section>
<section id="overview" hidden>
<section class="panel"><h2>وضعیت سرویس‌ها</h2><div id="services" class="service-grid"></div></section>
<div class="grid">
<div class="metric"><span>کل محتوا</span><strong id="contents">—</strong></div>
<div class="metric"><span>محتوای منتشرشده</span><strong id="published">—</strong></div>
<div class="metric"><span>در صف انتشار</span><strong id="queued">—</strong></div>
<div class="metric"><span>اجراهای ناموفق</span><strong id="failed">—</strong></div>
<div class="metric"><span>در انتظار تنظیم انتشار</span><strong id="paused">—</strong></div>
<div class="metric"><span>انتشار نیازمند بررسی</span><strong id="manual_review">—</strong></div>
<div class="metric"><span>محتوای مسدودشده</span><strong id="blocked">—</strong></div>
</div>
<section class="panel"><h2>آخرین محتواها</h2><table><thead><tr><th>عنوان</th><th>وضعیت انتشار</th><th>کنترل ایمنی</th><th>ایجاد</th></tr></thead><tbody id="contents_list"></tbody></table></section>
<section class="panel"><h2>آخرین اجراها</h2><table><thead><tr><th>شناسه</th><th>وضعیت</th><th>مرحله</th><th>شروع</th></tr></thead><tbody id="runs"></tbody></table></section>
<section class="panel"><h2>صف انتشار</h2><table><thead><tr><th>شناسه</th><th>وضعیت</th><th>تلاش‌ها</th><th>زمان‌بندی</th></tr></thead><tbody id="queue"></tbody></table></section>
<section class="panel"><h2>آخرین خطاها</h2><table><thead><tr><th>مرحله</th><th>نوع خطا</th><th>شناسه اجرا</th><th>زمان</th></tr></thead><tbody id="errors"></tbody></table></section>
<section class="panel"><h2>آخرین نمونه آمار اینستاگرام</h2><div id="analytics" class="metrics-list">هنوز آماری ثبت نشده است.</div></section>
<section class="panel"><h2>مصرف منابع ثبت‌شده (۳۰ روز اخیر)</h2><p class="muted">این اعداد مصرف ثبت‌شده توسط برنامه‌اند و نشان‌دهنده باقیمانده سهمیه حساب سرویس‌دهنده نیستند.</p><table><thead><tr><th>سرویس</th><th>شاخص</th><th>مقدار</th><th>واحد</th></tr></thead><tbody id="usage"></tbody></table></section>
</section>
</body></html>`;

const CSS = `:root{color-scheme:dark;font-family:Tahoma,Arial,sans-serif;background:#0b1220;color:#e8eef8}*{box-sizing:border-box}body{margin:0;padding:24px;max-width:1100px;margin-inline:auto}header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:24px}h1{font-size:24px;margin:0}h2{font-size:17px;margin:0 0 12px}p{color:#9eacc2;line-height:1.8}.panel,.metric{background:#121e30;border:1px solid #263650;border-radius:16px;padding:18px;margin-bottom:14px}.auth{display:flex;gap:10px;flex-wrap:wrap}.auth input{flex:1;min-width:220px;background:#0b1220;color:#fff;border:1px solid #334761;border-radius:10px;padding:12px}button{border:0;border-radius:10px;padding:12px 18px;background:#38bda6;color:#071b1a;font-weight:bold;cursor:pointer}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:18px 0}.service-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px}.service{padding:12px;background:#0b1220;border:1px solid #29384e;border-radius:10px}.service strong{display:block;margin-bottom:6px}.service span{font-size:12px;color:#a6f0dc}.metrics-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}.metrics-list p{margin:0;padding:10px;background:#0b1220;border-radius:8px}.metric span{display:block;color:#9eacc2;font-size:13px}.metric strong{display:block;font-size:30px;margin-top:8px;font-variant-numeric:tabular-nums}table{width:100%;border-collapse:collapse;margin-top:12px}th,td{text-align:right;padding:12px;border-bottom:1px solid #29384e;font-size:13px}.badge{display:inline-block;padding:4px 8px;border-radius:20px;background:#253c4a;color:#a6f0dc}.error{color:#ffb4a9}.muted{color:#9eacc2;font-size:12px}@media(max-width:600px){body{padding:14px}h1{font-size:20px}td,th{padding:8px}}`;

const JS = `const tokenInput=document.getElementById('token');const msg=document.getElementById('message');const labels={connected:'متصل',public:'Bucket عمومی آماده',configured:'تنظیم شده؛ اتصال بررسی نشده',unavailable:'در دسترس نیست',not_configured:'تنظیم نشده',not_public:'Bucket عمومی نیست'};const statusLabels={draft:'پیش‌نویس',queued:'در صف',published:'منتشرشده',failed:'ناموفق',blocked:'مسدود',passed:'عبور کرده',pending:'در انتظار',manual_review:'بررسی لازم'};document.getElementById('load').addEventListener('click',async()=>{const token=tokenInput.value.trim();if(!token){msg.textContent='کلید دسترسی را وارد کن.';return;}msg.textContent='در حال دریافت آمار...';msg.className='muted';try{const response=await fetch('/api/overview',{headers:{Authorization:'Bearer '+token},cache:'no-store'});if(!response.ok)throw new Error(response.status===401?'کلید دسترسی معتبر نیست.':'دریافت اطلاعات ناموفق بود.');const data=await response.json();for(const key of ['contents','published','queued','failed','paused','manual_review','blocked'])document.getElementById(key).textContent=data.counts[key]??0;const services=document.getElementById('services');services.replaceChildren();for(const [name,state] of Object.entries(data.services||{})){const card=document.createElement('div');card.className='service';const title=document.createElement('strong');title.textContent=name;const status=document.createElement('span');status.textContent=labels[state]||state;card.append(title,status);services.appendChild(card);}const fillRows=(id,rows,fields)=>{const body=document.getElementById(id);body.replaceChildren();for(const row of rows||[]){const tr=document.createElement('tr');for(const field of fields){const td=document.createElement('td');const value=row[field];td.textContent=value instanceof Date?value.toLocaleString('fa-IR'):String(value??'—');tr.appendChild(td);}body.appendChild(tr);}};fillRows('contents_list',(data.recent_contents||[]).map(r=>({...r,status:statusLabels[r.status]||r.status,safety_status:statusLabels[r.safety_status]||r.safety_status,created_local:new Date(r.created_at).toLocaleString('fa-IR')})),['title_fa','status','safety_status','created_local']);fillRows('runs',(data.recent_runs||[]).map(r=>({...r,short_id:String(r.id).slice(0,8),started_local:new Date(r.started_at).toLocaleString('fa-IR')})),['short_id','status','current_stage','started_local']);fillRows('queue',(data.recent_queue||[]).map(r=>({...r,short_id:String(r.id).slice(0,8),scheduled_local:new Date(r.scheduled_at).toLocaleString('fa-IR')})),['short_id','status','attempts','scheduled_local']);fillRows('errors',(data.recent_errors||[]).map(r=>({...r,short_run:String(r.run_id||'').slice(0,8),created_local:new Date(r.created_at).toLocaleString('fa-IR')})),['stage','error_type','short_run','created_local']);const metrics=document.getElementById('analytics');metrics.replaceChildren();for(const item of data.analytics_summary||[]){const row=document.createElement('p');row.textContent=item.metric_name+': '+Number(item.latest_value).toLocaleString('fa-IR')+' · رسانه '+String(item.media_id||'').slice(0,8)+' · '+new Date(item.captured_at).toLocaleString('fa-IR');metrics.appendChild(row);}if(!(data.analytics_summary||[]).length)metrics.textContent='هنوز آماری ثبت نشده است.';fillRows('usage',data.usage_summary||[],['service','metric','quantity','unit']);document.getElementById('overview').hidden=false;msg.textContent='اطلاعات عملیاتی به‌روز شد.';}catch(error){msg.textContent=error.message;msg.className='error';}finally{tokenInput.value='';}});`;

function constantTimeEqual(left, right) {
  const a = new TextEncoder().encode(left || "");
  const b = new TextEncoder().encode(right || "");
  let diff = a.length ^ b.length;
  const max = Math.max(a.length, b.length);
  for (let i = 0; i < max; i += 1) diff |= (a[i] || 0) ^ (b[i] || 0);
  return diff === 0;
}

function response(body, contentType, status = 200) {
  return new Response(body, {
    status,
    headers: {
      "Content-Type": contentType,
      "Cache-Control": "no-store, private",
      "X-Robots-Tag": "noindex, nofollow, noarchive",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
      "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
      "Cross-Origin-Resource-Policy": "same-origin",
      "X-Frame-Options": "DENY",
      "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
      "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    },
  });
}

function json(data, status = 200) {
  return response(JSON.stringify(data), "application/json; charset=utf-8", status);
}

function supabaseBaseUrl(env) {
  let parsed;
  try {
    parsed = new URL(env.SUPABASE_URL || "");
  } catch {
    throw new Error("Supabase URL is invalid");
  }
  if (parsed.protocol !== "https:" || parsed.username || parsed.password ||
      (parsed.port && parsed.port !== "443") || parsed.pathname !== "/" ||
      parsed.search || parsed.hash) {
    throw new Error("Supabase URL must be a root HTTPS URL");
  }
  return parsed.origin;
}

async function getJson(url, headers) {
  const result = await fetch(url, {
    headers, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(12000),
  });
  if (!result.ok) throw new Error(`Operational query failed: HTTP ${result.status}`);
  const declared = Number(result.headers.get("content-length") || 0);
  if (declared > 512 * 1024) throw new Error("Operational response exceeded the size limit");
  const raw = await result.text();
  if (new TextEncoder().encode(raw).byteLength > 512 * 1024) {
    throw new Error("Operational response exceeded the size limit");
  }
  try {
    return JSON.parse(raw);
  } catch {
    throw new Error("Operational response was not valid JSON");
  }
}

async function countRows(baseUrl, serviceKey, table, filter = "") {
  const url = `${baseUrl}/rest/v1/${encodeURIComponent(table)}?select=id${filter}&limit=1`;
  const result = await fetch(url, {
    method: "HEAD",
    headers: {
      apikey: serviceKey,
      Authorization: `Bearer ${serviceKey}`,
      Prefer: "count=exact",
    },
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(12000),
  });
  if (!result.ok) throw new Error(`Count query failed: HTTP ${result.status}`);
  const range = result.headers.get("content-range") || "";
  const match = range.match(/^(?:\d+-\d+|\*)\/(\d+|\*)$/);
  if (!match || match[1] === "*") throw new Error("Supabase did not return an exact row count");
  const total = Number(match[1]);
  if (!Number.isSafeInteger(total) || total < 0) throw new Error("Supabase returned an invalid row count");
  return total;
}

async function serviceStatuses(env, headers) {
  const result = { database: "connected", storage: "not_configured", instagram: "not_configured" };
  const base = supabaseBaseUrl(env);
  if (env.SUPABASE_MEDIA_BUCKET) {
    try {
      const url = `${base}/storage/v1/bucket/${encodeURIComponent(env.SUPABASE_MEDIA_BUCKET)}`;
      const bucket = await getJson(url, headers);
      result.storage = bucket.public === true ? "public" : "not_public";
    } catch {
      result.storage = "unavailable";
    }
  }
  if (env.INSTAGRAM_USER_ID && env.INSTAGRAM_ACCESS_TOKEN && /^v\d+\.\d+$/.test(env.META_GRAPH_API_VERSION || "") && /^\d+$/.test(env.INSTAGRAM_USER_ID)) {
    try {
      const url = `https://graph.facebook.com/${env.META_GRAPH_API_VERSION}/${env.INSTAGRAM_USER_ID}?fields=id`;
      const account = await getJson(url, { Authorization: `Bearer ${env.INSTAGRAM_ACCESS_TOKEN}` });
      result.instagram = String(account.id) === env.INSTAGRAM_USER_ID ? "connected" : "unavailable";
    } catch {
      result.instagram = "unavailable";
    }
  }
  return result;
}

async function overview(env) {
  const serviceKey = env.SUPABASE_SERVICE_ROLE_KEY;
  const headers = { apikey: serviceKey, Authorization: `Bearer ${serviceKey}` };
  const supabaseBase = supabaseBaseUrl(env);
  const base = `${supabaseBase}/rest/v1/`;
  const since = new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString();
  const urls = {
    contents: `${base}content_items?select=id,title_fa,status,safety_status,created_at&content_type=eq.educational&order=created_at.desc&limit=8`,
    runs: `${base}automation_runs?select=id,status,current_stage,started_at&order=started_at.desc&limit=8`,
    queue: `${base}publishing_queue?select=id,status,attempts,scheduled_at&order=scheduled_at.desc&limit=8`,
    errors: `${base}automation_errors?select=run_id,stage,error_type,created_at&order=created_at.desc&limit=8`,
    analytics: `${base}analytics?select=metric_name,metric_value,captured_at,external_media_id&order=captured_at.desc&limit=200`,
    usage: `${base}usage_events?select=service,metric,quantity,unit&occurred_at=gte.${encodeURIComponent(since)}&order=occurred_at.desc&limit=1000`,
  };
  const [contents, published, queued, failed, paused, manualReview, blocked, recent_contents, recent_runs, recent_queue, recent_errors, analytics, usage, services] = await Promise.all([
    countRows(supabaseBase, serviceKey, "content_items"),
    countRows(supabaseBase, serviceKey, "content_items", "&status=eq.published"),
    countRows(supabaseBase, serviceKey, "publishing_queue", "&status=eq.queued"),
    countRows(supabaseBase, serviceKey, "automation_runs", "&status=eq.failed"),
    countRows(supabaseBase, serviceKey, "automation_runs", "&status=eq.paused"),
    countRows(supabaseBase, serviceKey, "publishing_queue", "&status=eq.manual_review"),
    countRows(supabaseBase, serviceKey, "content_items", "&safety_status=eq.blocked"),
    getJson(urls.contents, headers),
    getJson(urls.runs, headers),
    getJson(urls.queue, headers),
    getJson(urls.errors, headers),
    getJson(urls.analytics, headers),
    getJson(urls.usage, headers),
    serviceStatuses(env, headers),
  ]);
  // Keep the latest sample for every metric/media pair. A global latest-per-metric
  // map would hide the performance of all but one post when several posts exist.
  const latest = new Map();
  for (const item of analytics) {
    const key = `${item.metric_name}:${item.external_media_id}`;
    if (!latest.has(key)) latest.set(key, {
      metric_name: item.metric_name,
      latest_value: Number(item.metric_value),
      media_id: item.external_media_id,
      captured_at: item.captured_at,
    });
  }
  const usageMap = new Map();
  for (const item of usage) {
    const key = `${item.service}:${item.metric}:${item.unit}`;
    const current = usageMap.get(key) || { service: item.service, metric: item.metric, quantity: 0, unit: item.unit };
    current.quantity += Number(item.quantity);
    usageMap.set(key, current);
  }
  return {
    counts: { contents, published, queued, failed, paused, manual_review: manualReview, blocked },
    services,
    recent_contents,
    recent_runs,
    recent_queue,
    recent_errors,
    analytics_summary: [...latest.values()],
    usage_summary: [...usageMap.values()].sort((a, b) => a.service.localeCompare(b.service)),
  };
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/healthz") {
      return json({ status: "ok" });
    }
    if (request.method === "GET" && url.pathname === "/") return response(PAGE, "text/html; charset=utf-8");
    if (request.method === "GET" && url.pathname === "/dashboard.css") return response(CSS, "text/css; charset=utf-8");
    if (request.method === "GET" && url.pathname === "/dashboard.js") return response(JS, "text/javascript; charset=utf-8");
    if (url.pathname !== "/api/overview" || request.method !== "GET") return response("Not found", "text/plain; charset=utf-8", 404);
    const authorization = request.headers.get("Authorization") || "";
    if (!env.ADMIN_DASHBOARD_TOKEN || env.ADMIN_DASHBOARD_TOKEN.length < 32 ||
        env.ADMIN_DASHBOARD_TOKEN.length > 256 || authorization.length > 264 ||
        !constantTimeEqual(authorization, `Bearer ${env.ADMIN_DASHBOARD_TOKEN}`)) {
      return json({ error: "Unauthorized" }, 401);
    }
    if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return json({ error: "Dashboard is not configured" }, 503);
    try {
      return json(await overview(env));
    } catch {
      return json({ error: "Unable to read operational status" }, 502);
    }
  },
};
