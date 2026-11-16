// DealBot Dashboard Client Scripts

async function toggleBotPause() {
  const btn = document.getElementById("pauseResumeBtn");
  const isPaused = btn.getAttribute("data-paused") === "true";
  const endpoint = isPaused ? "/api/resume" : "/api/pause";

  try {
    const res = await fetch(endpoint, { method: "POST" });
    const data = await res.json();
    updatePauseState(data.bot_paused);
  } catch (err) {
    console.error("Error toggling bot status:", err);
  }
}

function updatePauseState(isPaused) {
  const btn = document.getElementById("pauseResumeBtn");
  if (!btn) return;
  if (isPaused) {
    btn.setAttribute("data-paused", "true");
    btn.textContent = "▶ Resume Bot";
    btn.className = "btn btn-primary";
    const statusPill = document.getElementById("botStatusPill");
    if (statusPill) {
      statusPill.textContent = "PAUSED";
      statusPill.className = "badge badge-duplicate";
    }
  } else {
    btn.setAttribute("data-paused", "false");
    btn.textContent = "⏸ Pause Bot";
    btn.className = "btn btn-secondary";
    const statusPill = document.getElementById("botStatusPill");
    if (statusPill) {
      statusPill.textContent = "ACTIVE";
      statusPill.className = "badge badge-posted";
    }
  }
}

async function refreshLiveDeals() {
  const tbody = document.getElementById("dealsTableBody");
  if (!tbody) return;

  try {
    const res = await fetch("/api/deals");
    if (!res.ok) return;
    const data = await res.json();

    // Update stats strip if present
    if (data.stats) {
      const todayEl = document.getElementById("statToday");
      const weekEl = document.getElementById("statWeek");
      const allTimeEl = document.getElementById("statAllTime");
      const dupsEl = document.getElementById("statDups");
      if (todayEl) todayEl.textContent = data.stats.posted_today;
      if (weekEl) weekEl.textContent = data.stats.posted_week;
      if (allTimeEl) allTimeEl.textContent = data.stats.posted_all_time;
      if (dupsEl) dupsEl.textContent = data.stats.duplicates_skipped;
    }

    if (data.deals && data.deals.length > 0) {
      tbody.innerHTML = data.deals.map(d => {
        let badgeClass = "badge-posted";
        if (d.status === "duplicate") badgeClass = "badge-duplicate";
        else if (d.status === "stale") badgeClass = "badge-stale";
        else if (d.status === "failed") badgeClass = "badge-failed";
        else if (d.status === "unsupported_platform") badgeClass = "badge-unsupported";

        const timeStr = d.created_at ? new Date(d.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : "-";
        const link = d.affiliate_url || d.original_url || "#";

        return `
          <tr>
            <td>
              <strong><a href="${link}" target="_blank" style="color: inherit; text-decoration: none;">${escapeHtml(d.product_name || "Unknown Product")}</a></strong>
              ${d.has_photo ? ' 📷' : ''}
            </td>
            <td>${escapeHtml(d.platform || "Direct")}</td>
            <td>${escapeHtml(d.price || "-")}</td>
            <td>${escapeHtml(d.source_channel || "-")}</td>
            <td><span class="badge ${badgeClass}">${escapeHtml(d.status)}</span></td>
            <td>${timeStr}</td>
          </tr>
        `;
      }).join("");
    }
  } catch (err) {
    console.error("Failed to refresh deals:", err);
  }
}

function escapeHtml(text) {
  if (!text) return "";
  return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// Auto-refresh every 30 seconds
if (document.getElementById("dealsTableBody")) {
  setInterval(refreshLiveDeals, 30000);
}
