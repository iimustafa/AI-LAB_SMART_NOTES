// Every page works without this file. It makes them feel faster and calmer.

const toasts = document.querySelector("#toasts");

function prepareToast(toast) {
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "Close";
  close.onclick = () => toast.remove();
  toast.append(close);
  // Errors stay until they are closed, so nobody misses them.
  if (!toast.classList.contains("error")) setTimeout(() => toast.remove(), 6000);
}

function showError(text) {
  const toast = document.createElement("div");
  toast.className = "toast error";
  toast.textContent = text;
  toasts.append(toast);
  prepareToast(toast);
}

toasts.querySelectorAll(".toast").forEach(prepareToast);

async function loadPage(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(response.status);
  return new DOMParser().parseFromString(await response.text(), "text/html");
}

// AI forms: <form data-ai="#summary"> sends the form, then refreshes only #summary.
async function askAI(form) {
  if (form.dataset.busy) return;
  form.dataset.busy = "yes";
  const button = form.querySelector("button[type=submit]");
  const label = button.textContent;
  const hadFocus = form.contains(document.activeElement);
  const regions = form.dataset.ai.split(" ").map(id => document.querySelector(id));

  button.setAttribute("aria-disabled", "true");
  button.textContent = "Thinking…";
  regions.forEach(region => region.setAttribute("aria-busy", "true"));
  form.classList.add("mixing");

  try {
    const page = await loadPage(form.action, { method: "POST", body: new FormData(form) });
    const newToasts = [...page.querySelectorAll("#toasts .toast")];
    const failed = newToasts.some(toast => toast.classList.contains("error"));
    regions.forEach(region => {
      region.innerHTML = page.getElementById(region.id).innerHTML;
      region.classList.toggle("fresh", !failed);
    });
    newToasts.forEach(toast => { toasts.append(toast); prepareToast(toast); });
    // The clicked button may have been replaced: keep keyboard users in place.
    if (hadFocus && !form.isConnected) regions[0].focus({ preventScroll: true });
    if (!failed) regions.at(-1).scrollIntoView({ block: "nearest", behavior: "smooth" });
  } catch {
    showError("Could not reach Smart Notes. Check that the server is running and try again.");
  } finally {
    delete form.dataset.busy;
    form.classList.remove("mixing");
    button.removeAttribute("aria-disabled");
    button.textContent = label;
    regions.forEach(region => region.removeAttribute("aria-busy"));
  }
}

let unsaved = false;

document.addEventListener("submit", event => {
  if (event.target.dataset.ai) {
    event.preventDefault();
    askAI(event.target);
  } else {
    unsaved = false;
  }
});

document.addEventListener("click", event => {
  const chip = event.target.closest("[data-question]");
  if (chip) {
    chip.form.elements.question.value = chip.dataset.question;
    chip.form.requestSubmit();
  }

  const opener = event.target.closest("[data-dialog]");
  if (opener && !event.metaKey && !event.ctrlKey) {
    event.preventDefault();
    document.getElementById(opener.dataset.dialog).showModal();
  }
  // A click on the dimmed background closes the window.
  if (event.target.matches("dialog")) {
    const box = event.target.getBoundingClientRect();
    const inside = event.clientX >= box.left && event.clientX <= box.right &&
                   event.clientY >= box.top && event.clientY <= box.bottom;
    if (!inside) event.target.close();
  }

  // Idea mixer: deal two random notes without reloading.
  const shuffle = event.target.closest("[data-shuffle]");
  if (shuffle) {
    event.preventDefault();
    const selects = [...document.querySelectorAll(".slot select")];
    const ids = [...selects[0].options].map(option => option.value).filter(Boolean);
    selects.forEach(select => {
      select.value = ids.splice(Math.floor(Math.random() * ids.length), 1)[0];
      const slot = select.closest(".slot");
      slot.classList.remove("dealt");
      void slot.offsetWidth;  // restart the animation
      slot.classList.add("dealt");
    });
  }
});

// Search while typing. "/" jumps to the search box.
const search = document.querySelector("#search");
if (search) {
  let timer, request;
  const run = async () => {
    request?.abort();
    request = new AbortController();
    const query = search.value.trim();
    const url = query ? `?q=${encodeURIComponent(query)}` : location.pathname;
    try {
      const page = await loadPage(url, { signal: request.signal });
      document.querySelector("#results").innerHTML = page.querySelector("#results").innerHTML;
      history.replaceState(null, "", url);
    } catch (error) {
      if (error.name !== "AbortError") showError("Search did not work. Check that the server is running.");
    }
  };
  search.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(run, 200); });
  search.form.addEventListener("submit", event => { event.preventDefault(); clearTimeout(timer); run(); });
  document.addEventListener("keydown", event => {
    if (event.key === "/" && !event.target.closest("input, textarea, select")) {
      event.preventDefault();
      search.focus();
    }
  });
}

// Writing a note: grow with the text, count words, save with Ctrl/Cmd+Enter, warn before losing work.
const editor = document.querySelector("#editor");
if (editor) {
  const body = editor.elements.body;
  const count = document.querySelector("#word-count");
  const update = () => {
    body.style.height = "auto";
    body.style.height = `${body.scrollHeight + 4}px`;
    const words = body.value.trim().split(/\s+/).filter(Boolean).length;
    count.textContent = words === 1 ? "1 word" : `${words} words`;
  };
  update();
  editor.addEventListener("input", () => { unsaved = true; update(); });
  editor.addEventListener("keydown", event => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) editor.requestSubmit();
  });
  window.addEventListener("beforeunload", event => { if (unsaved) event.preventDefault(); });
}

// AI news: look for new models while the home page is open. The server decides if it is time.
const newsForm = document.querySelector("#news-form");
if (newsForm) {
  const checkNews = async () => {
    if (newsForm.dataset.busy) return;
    const data = new FormData(newsForm);
    data.set("auto", "yes");
    try {
      const page = await loadPage(newsForm.action, { method: "POST", body: data });
      const added = page.querySelector("#toasts .toast.success");
      if (!added) return;
      // Do not disturb someone who is searching or filtering.
      if (!location.search) {
        document.querySelector("#results").innerHTML = page.querySelector("#results").innerHTML;
      }
      toasts.append(added);
      prepareToast(added);
    } catch { /* nobody asked for this check, so stay quiet; it runs again later */ }
  };
  checkNews();
  setInterval(checkNews, 15 * 60 * 1000);
}
