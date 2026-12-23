const $ = (s) => document.querySelector(s);
const feed = $("#feed");
const notice = $("#notice");
const modal = $("#modal");
let currentSub = "popular";
let currentMode = "subreddit";
let currentSearch = "";
let activeSort = "hot";

function showNotice(message) {
  notice.textContent = message;
  notice.classList.remove("hidden");
}
function clearNotice() { notice.classList.add("hidden"); }
function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function compact(value = 0) {
  const n = Number(value) || 0;
  return n >= 1e6 ? (n/1e6).toFixed(1)+"m" : n >= 1e3 ? (n/1e3).toFixed(1)+"k" : String(n);
}
function timeAgo(timestamp) {
  if (!timestamp) return "";
  const mins = Math.max(1, Math.floor((Date.now()/1000 - timestamp)/60));
  if (mins < 60) return `${mins}m ago`;
  if (mins < 1440) return `${Math.floor(mins/60)}h ago`;
  return `${Math.floor(mins/1440)}d ago`;
}
function setLoading() {
  feed.innerHTML = '<div class="loading"><span class="spinner"></span> Loading conversations...</div>';
}
async function api(path) {
  const response = await fetch(path);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Something went wrong.");
  return data;
}
function postCard(post) {
  const safeId = escapeHtml(post.id || "");
  const sub = escapeHtml(post.subreddit || "reddit");
  const title = escapeHtml(post.title);
  const excerpt = post.selftext ? `<p class="post-excerpt">${escapeHtml(post.selftext)}</p>` : "";
  const flair = post.link_flair_text ? `<span class="flair">${escapeHtml(post.link_flair_text)}</span>` : "";
  return `<article class="post-card">
    <div class="post-meta"><span class="community-dot">${escapeHtml(sub[0] || "r").toLowerCase()}</span><strong>r/${sub}</strong><span class="meta-sep">·</span><span>u/${escapeHtml(post.author || "[deleted]")}</span><span class="meta-sep">·</span><span>${timeAgo(post.created_utc)}</span>${post.over_18 ? '<span class="flair">18+</span>' : ""}</div>
    <h3 class="post-title" data-post="${safeId}">${title}</h3>${excerpt}
    <div class="post-actions"><span class="post-action">▲ ${compact(post.score)}</span><span class="post-action comments" data-post="${safeId}">▤ ${compact(post.num_comments)} comments</span>${flair}</div>
  </article>`;
}
function renderPosts(posts) {
  if (!posts || !posts.length) {
    feed.innerHTML = '<div class="empty">Nothing to show here yet.</div>';
    return;
  }
  feed.innerHTML = posts.map(postCard).join("");
  feed.querySelectorAll("[data-post]").forEach(el => el.addEventListener("click", () => openPost(el.dataset.post)));
}
async function loadSubreddit(name, sort = "hot") {
  currentSub = name;
  currentMode = "subreddit";
  activeSort = sort;
  $("#sort-select").value = sort;
  $("#welcome").classList.toggle("hidden", name !== "popular");
  $("#feed-eyebrow").textContent = name === "popular" ? "YOUR DAILY SCROLL" : "COMMUNITY FEED";
  $("#feed-title").textContent = name === "popular" ? "Popular right now" : `r/${name}`;
  clearNotice(); setLoading();
  try {
    const data = await api(`/api/subreddit/${encodeURIComponent(name === "popular" ? "popular" : name)}?sort=${sort}`);
    renderPosts(data.posts);
  } catch (error) {
    feed.innerHTML = '<div class="empty">We couldn’t load this feed.</div>';
    showNotice(error.message + " Reddit may restrict unauthenticated public requests. Try again later.");
  }
}
async function search(query) {
  if (!query.trim()) return;
  currentMode = "search"; currentSearch = query.trim();
  $("#welcome").classList.add("hidden");
  $("#feed-eyebrow").textContent = "SEARCH RESULTS";
  $("#feed-title").textContent = `Results for “${query.trim()}”`;
  clearNotice(); setLoading();
  try {
    const data = await api(`/api/search?q=${encodeURIComponent(query.trim())}`);
    renderPosts(data.posts);
  } catch (error) {
    feed.innerHTML = '<div class="empty">Search is unavailable right now.</div>';
    showNotice(error.message);
  }
}
async function openPost(id) {
  if (!id) return;
  modal.classList.remove("hidden");
  $("#modal-content").innerHTML = '<div class="loading"><span class="spinner"></span> Loading discussion...</div>';
  try {
    const data = await api(`/api/post/${encodeURIComponent(id)}`);
    const post = data.post || {};
    const comments = data.comments || [];
    $("#modal-content").innerHTML = `<div class="modal-post"><div class="post-meta"><strong>r/${escapeHtml(post.subreddit || "")}</strong><span>·</span><span>u/${escapeHtml(post.author || "")}</span></div><h2>${escapeHtml(post.title || "Post")}</h2><p>${escapeHtml(post.selftext || "")}</p><div class="post-actions">▲ ${compact(post.score)} &nbsp; · &nbsp; ${compact(comments.length)} comments</div></div><h3 class="comments-heading">Comments (${compact(comments.length)})</h3>${comments.length ? comments.map(c => `<div class="comment depth-${Math.min(c.depth,8)}"><div class="comment-meta">u/${escapeHtml(c.author)} · ▲ ${compact(c.score)} · ${timeAgo(c.created_utc)}</div><div class="comment-body">${escapeHtml(c.body)}</div></div>`).join("") : '<div class="empty">No comments available.</div>'}`;
  } catch (error) {
    $("#modal-content").innerHTML = `<div class="notice">${escapeHtml(error.message)}</div>`;
  }
}
$("#search-form").addEventListener("submit", e => { e.preventDefault(); search($("#search-input").value); });
$("#sort-select").addEventListener("change", e => {
  if (currentMode === "subreddit") loadSubreddit(currentSub, e.target.value);
});
document.querySelectorAll("[data-subreddit]").forEach(el => el.addEventListener("click", () => loadSubreddit(el.dataset.subreddit)));
document.querySelectorAll("[data-view]").forEach(el => el.addEventListener("click", () => {
  document.querySelectorAll("[data-view]").forEach(x => x.classList.remove("active"));
  el.classList.add("active");
  loadSubreddit(el.dataset.view === "popular" ? "popular" : "popular", "hot");
}));
$("#close-modal").addEventListener("click", () => modal.classList.add("hidden"));
modal.addEventListener("click", e => { if (e.target === modal) modal.classList.add("hidden"); });
document.addEventListener("keydown", e => { if (e.key === "Escape") modal.classList.add("hidden"); });
$("#theme-toggle").addEventListener("click", () => document.documentElement.classList.toggle("light"));
loadSubreddit("popular");
