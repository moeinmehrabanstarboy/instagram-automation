const API_ROOT = "https://api.github.com";

function constantTimeEqual(left, right) {
  const a = new TextEncoder().encode(left || "");
  const b = new TextEncoder().encode(right || "");
  let diff = a.length ^ b.length;
  const max = Math.max(a.length, b.length);
  for (let index = 0; index < max; index += 1) {
    diff |= (a[index] || 0) ^ (b[index] || 0);
  }
  return diff === 0;
}

function base64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function utf8(value) {
  return new TextEncoder().encode(value);
}

function derLength(length) {
  if (length < 0x80) return Uint8Array.of(length);
  const bytes = [];
  let value = length;
  while (value > 0) {
    bytes.unshift(value & 0xff);
    value >>>= 8;
  }
  return Uint8Array.of(0x80 | bytes.length, ...bytes);
}

function wrapPkcs1AsPkcs8(pkcs1) {
  const algorithm = Uint8Array.of(
    0x30, 0x0d, 0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01, 0x01, 0x05, 0x00,
  );
  const version = Uint8Array.of(0x02, 0x01, 0x00);
  const octetLength = derLength(pkcs1.length);
  const octet = new Uint8Array(1 + octetLength.length + pkcs1.length);
  octet[0] = 0x04;
  octet.set(octetLength, 1);
  octet.set(pkcs1, 1 + octetLength.length);
  const content = new Uint8Array(version.length + algorithm.length + octet.length);
  content.set(version, 0);
  content.set(algorithm, version.length);
  content.set(octet, version.length + algorithm.length);
  const sequenceLength = derLength(content.length);
  const result = new Uint8Array(1 + sequenceLength.length + content.length);
  result[0] = 0x30;
  result.set(sequenceLength, 1);
  result.set(content, 1 + sequenceLength.length);
  return result;
}

async function createGitHubAppJwt(env) {
  if (!/^\d+$/.test(env.GITHUB_APP_ID || "")) throw new Error("GITHUB_APP_ID is invalid");
  const pem = String(env.GITHUB_APP_PRIVATE_KEY || "").replace(/\\n/g, "\n");
  const isPkcs1 = pem.includes("-----BEGIN RSA PRIVATE KEY-----");
  const begin = isPkcs1 ? "-----BEGIN RSA PRIVATE KEY-----" : "-----BEGIN PRIVATE KEY-----";
  const end = isPkcs1 ? "-----END RSA PRIVATE KEY-----" : "-----END PRIVATE KEY-----";
  if (!pem.includes(begin) || !pem.includes(end)) throw new Error("GITHUB_APP_PRIVATE_KEY must be a PKCS#8 or RSA PKCS#1 PEM key");
  const body = pem.replace(begin, "").replace(end, "").replace(/\s/g, "");
  if (!body || !/^[A-Za-z0-9+/=]+$/.test(body)) throw new Error("GITHUB_APP_PRIVATE_KEY is invalid");
  let der = Uint8Array.from(atob(body), (character) => character.charCodeAt(0));
  if (isPkcs1) der = wrapPkcs1AsPkcs8(der);
  const key = await crypto.subtle.importKey(
    "pkcs8", der, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"],
  );
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(utf8(JSON.stringify({ alg: "RS256", typ: "JWT" })));
  const payload = base64Url(utf8(JSON.stringify({ iss: env.GITHUB_APP_ID, iat: now - 60, exp: now + 540 })));
  const message = `${header}.${payload}`;
  const signature = new Uint8Array(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, utf8(message)));
  return `${message}.${base64Url(signature)}`;
}

async function githubInstallationToken(env) {
  if (env.GITHUB_DISPATCH_TOKEN) {
    if (typeof env.GITHUB_DISPATCH_TOKEN !== "string" ||
        env.GITHUB_DISPATCH_TOKEN.length < 20 || env.GITHUB_DISPATCH_TOKEN.length > 512) {
      throw new Error("GITHUB_DISPATCH_TOKEN is invalid");
    }
    return env.GITHUB_DISPATCH_TOKEN;
  }
  if (!/^\d+$/.test(env.GITHUB_INSTALLATION_ID || "")) {
    throw new Error("GITHUB_INSTALLATION_ID is required when using GitHub App authentication");
  }
  const jwt = await createGitHubAppJwt(env);
  const response = await fetch(
    `${API_ROOT}/app/installations/${env.GITHUB_INSTALLATION_ID}/access_tokens`,
    {
      method: "POST",
      redirect: "error",
      signal: AbortSignal.timeout(12000),
      headers: {
        Authorization: `Bearer ${jwt}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "truth-trail-scheduler",
      },
      body: JSON.stringify({}),
    },
  );
  if (!response.ok) throw new Error(`GitHub App installation token request failed with HTTP ${response.status}`);
  const declared = Number(response.headers.get("content-length") || 0);
  if (declared > 32_000) throw new Error("GitHub App token response exceeded the size limit");
  const raw = await response.text();
  if (new TextEncoder().encode(raw).byteLength > 32_000) {
    throw new Error("GitHub App token response exceeded the size limit");
  }
  let payload;
  try { payload = JSON.parse(raw); } catch { throw new Error("GitHub App token response was invalid"); }
  if (!payload || typeof payload.token !== "string" || payload.token.length < 20 || payload.token.length > 4096) {
    throw new Error("GitHub App returned an invalid installation token response");
  }
  return payload.token;
}

export function shouldDispatchAtLocalTime(now, timezone = "Europe/Berlin") {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: timezone,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(now);
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return values.hour === "08" && values.minute === "17";
}

async function dailyRunId() {
  const day = new Date().toISOString().slice(0, 10);
  const digest = new Uint8Array(
    await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`truth-trail:${day}`)),
  ).slice(0, 16);
  digest[6] = (digest[6] & 0x0f) | 0x50;
  digest[8] = (digest[8] & 0x3f) | 0x80;
  const hex = [...digest].map((value) => value.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function safeRepositoryName(value) {
  if (typeof value !== "string") return undefined;
  const [owner, repo, ...extra] = value.split("/");
  if (extra.length || !/^[A-Za-z0-9-]{1,39}$/.test(owner || "") ||
      !/^[A-Za-z0-9_.-]{1,100}$/.test(repo || "")) return undefined;
  return value;
}

async function notifyDispatchFailure(env, error) {
  const target = env.NOTIFICATION_WEBHOOK_URL;
  if (!target) return;
  let parsed;
  try {
    parsed = new URL(target);
  } catch {
    return;
  }
  if (parsed.protocol !== "https:" || parsed.username || parsed.password || parsed.hash ||
      (parsed.port && parsed.port !== "443")) return;
  try {
    await fetch(target, {
      method: "POST",
      redirect: "error",
      signal: AbortSignal.timeout(5000),
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event: "scheduler_dispatch_failed",
        ...(safeRepositoryName(env.GITHUB_REPOSITORY)
          ? { repository: safeRepositoryName(env.GITHUB_REPOSITORY) }
          : {}),
        error_type: error instanceof Error && /^[A-Za-z][A-Za-z0-9_]{0,63}$/.test(error.name)
          ? error.name : "DispatchError",
        occurred_at: new Date().toISOString(),
      }),
    });
  } catch {
    // Notification failure must not mask the original scheduler failure.
  }
}

async function dispatch(env) {
  if (!env.GITHUB_REPOSITORY) throw new Error("Missing GITHUB_REPOSITORY secret");
  const [owner, repo] = env.GITHUB_REPOSITORY.split("/");
  if (!/^[A-Za-z0-9-]{1,39}$/.test(owner || "") || !/^[A-Za-z0-9_.-]{1,100}$/.test(repo || "") ||
      env.GITHUB_REPOSITORY.split("/").length !== 2) {
    throw new Error("GITHUB_REPOSITORY must use a valid owner/repository identifier");
  }
  const accessToken = await githubInstallationToken(env);
  const response = await fetch(
    `${API_ROOT}/repos/${owner}/${repo}/actions/workflows/content-pipeline.yml/dispatches`,
    {
      method: "POST",
      redirect: "error",
      signal: AbortSignal.timeout(12000),
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "truth-trail-scheduler",
      },
      body: JSON.stringify({ ref: "main", inputs: { run_id: await dailyRunId() } }),
    },
  );
  if (response.status !== 204) {
    throw new Error(`GitHub workflow dispatch failed with HTTP ${response.status}`);
  }
  return { dispatched: true, repository: env.GITHUB_REPOSITORY, ref: "main" };
}

export default {
  async scheduled(_controller, env, ctx) {
    try {
      if (!shouldDispatchAtLocalTime(new Date(), env.TIMEZONE || "Europe/Berlin")) return;
    } catch (error) {
      console.error("Invalid TIMEZONE setting");
      ctx.waitUntil(notifyDispatchFailure(env, error));
      return;
    }
    ctx.waitUntil(dispatch(env).catch(async (error) => {
      console.error(error instanceof Error ? error.name : "DispatchError");
      await notifyDispatchFailure(env, error);
    }));
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/healthz") {
      return Response.json(
        { status: "ok" },
        {
          headers: {
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
          },
        },
      );
    }
    if (request.method !== "POST" || url.pathname !== "/dispatch") {
      return new Response("Not found", { status: 404 });
    }
    const expected = env.MANUAL_TRIGGER_TOKEN;
    if (!expected || expected.length < 32 || expected.length > 256 ||
        (request.headers.get("Authorization") || "").length > 264 || !constantTimeEqual(
      request.headers.get("Authorization") || "", `Bearer ${expected}`
    )) {
      return new Response("Unauthorized", { status: 401 });
    }
    const suppliedLength = Number(request.headers.get("Content-Length") || 0);
    if (suppliedLength > 0 || request.body !== null) {
      return new Response("Request body is not accepted", { status: 400 });
    }
    try {
      const result = await dispatch(env);
      return Response.json(result, { status: 202 });
    } catch (error) {
      await notifyDispatchFailure(env, error);
      const errorType = error instanceof Error && /^[A-Za-z][A-Za-z0-9_]{0,63}$/.test(error.name)
        ? error.name : "DispatchError";
      return Response.json({ error: "Workflow dispatch failed", error_type: errorType }, { status: 502 });
    }
  },
};
