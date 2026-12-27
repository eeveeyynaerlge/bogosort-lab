// Hosted API: shared across all Bogosort Lab visitors.
const API_BASE = "https://bogosort-lab-api.onrender.com";

const $ = (id) => document.getElementById(id);
let values = [];
let jobId = null;
let pollTimer = null;
let bestAttempts = null;
let bestArray = null;
let bestPercent = -1;
let bestRunAttempts = 0;
let lastSubmissionAt = 0;
let submissionInFlight = false;

function getClientId() {
  try {
    let id = localStorage.getItem("bogosort-client-id");
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem("bogosort-client-id", id);
    }
    return id;
  } catch {
    return `temporary-${Math.random().toString(36).slice(2)}-${Date.now()}`;
  }
}
const CLIENT_ID = getClientId();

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
function correctPositionScore(items) {
  const ordered = [...items].sort((a, b) => a - b);
  const correct = items.reduce((total, value, index) => total + (value === ordered[index] ? 1 : 0), 0);
  return {correct, percent: Math.round(correct / items.length * 100)};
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
function updateSharedLength(length) {
  $("sharedLength").textContent = Number(length).toLocaleString();
}
async function refreshSharedLength() {
  try {
    const response = await fetch(`${API_BASE}/api/shared`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Couldn't load shared list.");
    updateSharedLength(data.list_length);
    $("sharedMessage").textContent = "Connected. Your device can contribute to the shared list.";
  } catch (error) {
    $("sharedMessage").textContent = `Shared list unavailable: ${error.message}`;
  }
}
async function sendBestContribution() {
  if (!bestArray || submissionInFlight) return;
  submissionInFlight = true;
  lastSubmissionAt = Date.now();
  try {
    const response = await fetch(`${API_BASE}/api/contribute`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        client_id: CLIENT_ID,
        array: bestArray,
        attempts: bestRunAttempts
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Contribution rejected.");
    updateSharedLength(data.list_length);
    $("sharedMessage").textContent =
      `Shared list: ${data.list_length.toLocaleString()} device contribution(s). Your best: ${data.your_best_percent}%.`;
  } catch (error) {
    $("sharedMessage").textContent = `Contribution failed: ${error.message}`;
  } finally {
    submissionInFlight = false;
  }
}
function considerBest(array, attempts) {
  const score = correctPositionScore(array);
  if (score.percent > bestPercent) {
    bestPercent = score.percent;
    bestArray = [...array];
    bestRunAttempts = attempts;
    $("best").textContent = `${bestPercent}%`;
    if (bestPercent >= 60) sendBestContribution();
  }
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
    bestArray = null;
    bestPercent = -1;
    bestRunAttempts = 0;
    lastSubmissionAt = Date.now();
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
    if (data.current_array) {
      values = data.current_array;
      renderBars();
      considerBest(values, data.attempts);
    }
    if (Date.now() - lastSubmissionAt >= 5000) sendBestContribution();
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
refreshSharedLength();
