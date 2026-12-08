// "Feed with my commits": read a user's PUBLIC pushes from GitHub's open API (no login, no token).
//
//   GET https://api.github.com/users/<user>/events/public     -> recent PushEvents
//   GET https://api.github.com/repos/<repo>/compare/<before>...<head>   -> the commits inside one push
//
// Limits (be nice to it): 60 requests per hour per IP address without a token. One sync uses 1 request for
// the events plus up to MAX_COMPARE more. GitHub's push events no longer list commits themselves
// (only the before/head hashes), which is why the compare call is needed to read the commit messages.
import { D } from "./data.js";

const API = "https://api.github.com";
export const MAX_COMPARE = 4;           // look inside at most this many pushes per sync
export const FIRST_LOOKBACK_H = 24;     // the very first sync looks back this far

export class GitHubError extends Error {
  constructor(kind, message) { super(message); this.kind = kind; }
}

export const looksLikeGitHubUser = (u) => /^[a-z\d](?:[a-z\d-]{0,38})$/i.test(u);

function explain(res) {
  const remaining = res.headers.get("x-ratelimit-remaining");
  if ((res.status === 403 || res.status === 429) && (remaining === "0" || res.headers.get("retry-after") || res.status === 429)) {
    const reset = Number(res.headers.get("x-ratelimit-reset")) * 1000;
    const when = reset ? new Date(reset).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "in a while";
    return new GitHubError("rate", `GitHub's free limit (60 requests an hour per network) is used up. Try again after ${when}.`);
  }
  if (res.status === 404) return new GitHubError("notfound", "GitHub says there is no public data for that name.");
  return new GitHubError("http", `GitHub answered ${res.status}. Try again later.`);
}

async function getJson(url, fetchImpl) {
  let res;
  try {
    res = await fetchImpl(url, { headers: { Accept: "application/vnd.github+json" } });
  } catch (e) {
    throw new GitHubError("network", "Could not reach GitHub (offline, or blocked by a browser extension?).");
  }
  if (!res.ok) throw explain(res);
  return { json: await res.json(), remaining: res.headers.get("x-ratelimit-remaining") };
}

const ignored = (subject) => D.config.IGNORE_SUBJECTS.some((p) => subject.startsWith(p));

/**
 * Pushes since `sinceMs`. Returns { commits: [[ms, subject], ...], pushes, looked, remaining }.
 * `commits` is exact for the pushes we could open; other pushes count as 1 commit each ("a push").
 */
export async function fetchCommits(user, sinceMs, fetchImpl = (...a) => fetch(...a)) {
  const ev = await getJson(`${API}/users/${encodeURIComponent(user)}/events/public?per_page=100`, fetchImpl);
  let remaining = ev.remaining;
  const pushes = (Array.isArray(ev.json) ? ev.json : [])
    .filter((e) => e.type === "PushEvent" && Date.parse(e.created_at) > sinceMs)
    .sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
  const commits = [];
  let looked = 0;
  const newest = pushes.slice(-MAX_COMPARE);                // open the newest few pushes
  for (const p of pushes) {
    const at = Date.parse(p.created_at);
    const pl = p.payload || {};
    let msgs = null;
    if (Array.isArray(pl.commits) && pl.commits.length) {   // older event format: messages are inline
      msgs = pl.commits.map((c) => String(c.message || "").split("\n")[0]);
    } else if (newest.includes(p) && pl.head && pl.before && !/^0+$/.test(pl.before) && p.repo && p.repo.name) {
      try {
        const cmp = await getJson(`${API}/repos/${p.repo.name}/compare/${pl.before}...${pl.head}`, fetchImpl);
        remaining = cmp.remaining;
        const list = (cmp.json.commits || []).filter((c) => (c.parents || []).length < 2);      // no merge commits (like the CLI)
        msgs = list.map((c) => String((c.commit && c.commit.message) || "").split("\n")[0]);
        looked += 1;
      } catch (e) {
        if (e.kind === "rate") { if (!commits.length) throw e; }       // out of requests: keep what we have
      }
    }
    if (!msgs) msgs = ["push"];                              // fallback: one push = one commit
    for (const m of msgs) if (!ignored(m)) commits.push([at, m]);
  }
  return { commits, pushes: pushes.length, looked, remaining };
}
