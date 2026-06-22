function startStream() {
  const bubbles = document.querySelectorAll(".pending-stream");
  const bubble = bubbles[bubbles.length - 1];
  if (!bubble) return;

  bubble.classList.remove("pending-stream");
  bubble.classList.add("typing");

  const threadId = document.querySelector("[data-thread-id]")?.dataset.threadId;
  const es = new EventSource(bubble.dataset.streamUrl);

  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      if (data.type === "tool") {
        const label = data.name.replace(/_/g, " ");
        const args = data.args && Object.keys(data.args).length
          ? JSON.stringify(data.args, null, 2)
          : null;
        const toolEl = document.createElement("div");
        toolEl.className = "message tool";
        toolEl.innerHTML = `<span class="tool-name">🔧 ${label}</span>${args ? `<pre class="tool-args">${args}</pre>` : ""}`;
        bubble.parentElement.insertBefore(toolEl, bubble);
        if (document.getElementById("show-tools")?.checked) scrollToBottom();
      } else if (data.type === "token") {
        bubble.classList.remove("typing");
        bubble.insertAdjacentText("beforeend", data.content);
        scrollToBottom();
      } else if (data.type === "done") {
        es.close();
        if (!bubble.textContent.trim()) {
          bubble.remove();
        } else {
          bubble.innerHTML = marked.parse(bubble.textContent);
          scrollToBottom();
        }
        if (threadId) pollInterrupt(threadId);
      }
    } catch (_) {}
  };

  es.onerror = () => es.close();
}

function pollInterrupt(threadId) {
  fetch(`/interrupt/${threadId}`)
    .then(r => r.text())
    .then(html => {
      const zone = document.getElementById("interrupt-zone");
      if (zone && html.trim()) { zone.innerHTML = html; htmx.process(zone); }
    });
}

function showCancelReason(threadId) {
  document.getElementById(`interrupt-actions-${threadId}`).classList.add("hidden");
  document.getElementById(`cancel-form-${threadId}`).classList.remove("hidden");
  document.querySelector(`#cancel-form-${threadId} input[name="reason"]`).focus();
}

function onFileSelected(input) {
  const zone = document.getElementById("file-preview-zone");
  const file = input.files[0];
  if (!file) { zone.innerHTML = ""; return; }

  if (file.type.startsWith("image/")) {
    const reader = new FileReader();
    reader.onload = (e) => {
      zone.innerHTML = `<div class="file-preview"><img src="${e.target.result}" alt="preview" /><button type="button" onclick="clearFile()">✕</button></div>`;
    };
    reader.readAsDataURL(file);
  } else {
    zone.innerHTML = `<div class="file-preview pdf"><span>📄 ${file.name}</span><button type="button" onclick="clearFile()">✕</button></div>`;
  }
}

function clearFile() {
  document.getElementById("file-input").value = "";
  document.getElementById("file-preview-zone").innerHTML = "";
}

function toggleSidebar() {
  document.getElementById("app").classList.toggle("sidebar-open");
}

function scrollToBottom() {
  const win = document.getElementById("chat-window");
  if (win) win.scrollTop = win.scrollHeight;
}

// Tools toggle — show/hide all tool bubbles
function applyToolsToggle() {
  const saved = localStorage.getItem("show-tools");
  const on = saved === null ? true : saved === "true";
  const checkbox = document.getElementById("show-tools");
  if (checkbox) checkbox.checked = on;
  document.body.classList.toggle("show-tools", on);
}

document.addEventListener("change", function (e) {
  if (e.target.id === "show-tools") {
    localStorage.setItem("show-tools", e.target.checked);
    document.body.classList.toggle("show-tools", e.target.checked);
  }
});

applyToolsToggle();
document.addEventListener("htmx:afterSettle", applyToolsToggle);

// Palette switcher
(function () {
  const saved = localStorage.getItem("palette") || "";
  applyPalette(saved);

  document.querySelectorAll(".palette-swatch").forEach(swatch => {
    swatch.addEventListener("click", () => {
      const p = swatch.dataset.palette;
      localStorage.setItem("palette", p);
      applyPalette(p);
    });
  });

  function applyPalette(name) {
    document.body.className = document.body.className
      .replace(/\bpalette-\S+/g, "").trim();
    if (name) document.body.classList.add("palette-" + name);
    document.querySelectorAll(".palette-swatch").forEach(s => {
      s.classList.toggle("active", s.dataset.palette === name);
    });
  }
})();
