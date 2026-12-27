// Set this to your deployed Render URL, e.g. https://your-app.onrender.com
const API_BASE = "https://bogosort-lab-api.onrender.com";

const $ = (id) => document.getElementById(id);
let values = [];
let jobId = null;
let pollTimer = null;
let bestAttempts = null;

function shuffle(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}
function randomArray(n) {
  return shuffle(Array.from({length: n}, (_, i) => i + 1));
}
function renderBars() {
  const max = Math.max(...values, 1);
  $("bars").innerHTML = "";
  values.forEach((value) => {
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.style.height = `${Math.max(12, value / max * 175)}px`;
    const label = document.createElement("span");
    label.textContent = value;
    bar.appendChild(label);
    $("bars").appendChild(bar);
  });
}
function setState(text) { $("state").textContent = text; }
function setRunning(running) {
  $("start").disabled = running;
  $("newArray").disabled = running;
  $("stop").disabled = !running;
}
function newArray() {
  const n = Math.max(2, Math.min(7, Number($("size").value) || 5));
  $("size").value = n;
  values = randomArray(n);
  renderBars();
  $("status").textContent = "Ready to be sorted";
  $("attempts").textContent = "0";
  $("elapsed").textContent = "0.00s";
  $("best").textContent = bestAttempts?.toLocaleString() ?? "—";
  $("message").textContent = "Fresh array generated. What could possibly go wrong?";
  setState("IDLE");
}
async function startSort() {
  try {
    const response = await fetch(`${API_BASE}/api/start`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({array: values, max_attempts: Number($("limit").value)})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not start the job.");
    jobId = data.job_id;
    setRunning(true);
    setState("RUNNING");
    $("status").textContent = "Shuffling…";
    $("message").textContent = "The server is trying its luck.";
    pollTimer = setInterval(checkStatus, 350);
  } catch (error) {
    $("message").textContent = `Error: ${error.message}`;
  }
}
async function checkStatus() {
  if (!jobId) return;
  try {
    const response = await fetch(`${API_BASE}/api/status/${jobId}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Status request failed.");
    $("attempts").textContent = data.attempts.toLocaleString();
    $("elapsed").textContent = `${data.elapsed_seconds.toFixed(2)}s`;
    if (data.best_attempts) $("best").textContent = data.best_attempts.toLocaleString();
    if (data.current_array) {
      values = data.current_array;
      renderBars();
    }
    if (data.status !== "running") {
      clearInterval(pollTimer);
      setRunning(false);
      setState(data.status.toUpperCase());
      $("status").textContent = data.status === "sorted" ? "Sorted! Against all odds." : "Experiment finished";
      $("message").textContent = data.message;
      if (data.status === "sorted") bestAttempts = data.attempts;
      jobId = null;
    }
  } catch (error) {
    clearInterval(pollTimer);
    setRunning(false);
    setState("ERROR");
    $("message").textContent = `Error: ${error.message}`;
  }
}
async function stopSort() {
  if (!jobId) return;
  try {
    await fetch(`${API_BASE}/api/stop/${jobId}`, {method: "POST"});
    $("message").textContent = "Stop requested…";
  } catch (error) {
    $("message").textContent = `Couldn't stop job: ${error.message}`;
  }
}
$("newArray").addEventListener("click", newArray);
$("start").addEventListener("click", startSort);
$("stop").addEventListener("click", stopSort);
newArray();